"""Pose-driven fabric folds on a continuous dressed panel.
A small, deterministic deformation proxy, not a cloth solver: avoids unattached
sleeve/top pieces and supports motion-lag shape targets without moving skin.
"""
import numpy as np
import kinematics as K

def fit_top(q,weights,faces,labels):
    """Continuous relaxed top: ease the waist/chest, join the actual collar.
    Never push exposed skin vertices. Preserve the shoulder/arm attachment.
    """
    q=np.array(q,copy=True);out=q.copy()
    cloth=set(i for f,m in zip(faces,labels) if m==1 for i in f)
    outside=set(i for f,m in zip(faces,labels) if m!=1 for i in f)
    torso=np.array([sum(w.get(n,0) for n in ('pelvis','spine','chest','neck')) for w in weights])
    # Smooth generous ease through waist/chest with a taper near shoulders.
    for i in sorted(cloth-outside):
        x,y,z=q[i];a=float(K.smooth((torso[i]-.45)/.42))
        if z<1.36:
            rx=float(np.interp(z,[.94,1.03,1.12,1.22,1.30,1.36],[.20,.204,.194,.204,.207,.15]))
            ry=float(np.interp(z,[.94,1.03,1.12,1.22,1.30,1.36],[.145,.145,.135,.145,.124,.09]))
            cy=-.032
            d=np.array([x,y-cy]);r=float(np.linalg.norm(d/[rx,ry]))
            if r>.15:
                # Only expand the cloth, do not press it into the donor.
                target=d*max(1,1/r)
                blend=a*float(K.smooth((z-.94)/.07))*float(K.smooth((1.37-z)/.065))
                out[i,:2]=q[i,:2]+blend*(target-d)
    # Join the actual donor's small, slanted neckline to a standing collar.
    # The original open neck edge is unambiguous (one 52-vertex boundary).
    from collections import Counter
    edges=Counter(tuple(sorted((f[j],f[(j+1)%len(f)]))) for f in faces for j in range(len(f)))
    neck=set(i for e,n in edges.items() if n==1 for i in e if q[i,2]>1.34)
    for i in neck:
        x,y,z=q[i];theta=np.arctan2((y+.024)/.045,x/.069)
        out[i]=[.078*np.cos(theta),.012+.071*np.sin(theta),1.411]
    return out

def add_folds(ob,q,weights,faces,labels):
    # Only the interior of the woven shirt region can move. Mixed skin/cloth
    # boundaries stay fixed to prevent a sleeve seam from tearing.
    cloth=set(i for f,m in zip(faces,labels) if m==1 for i in f)
    other=set(i for f,m in zip(faces,labels) if m!=1 for i in f)
    inside=np.array(sorted(cloth-other),int)
    ob.data.update()
    normals=np.array([tuple(v.normal) for v in ob.data.vertices],float)
    z=q[:,2];x=q[:,0];y=q[:,1]
    # Base ease: a little fabric thickness with more slack at waist than arms.
    torso=np.array([sum(w.get(n,0) for n in ('pelvis','spine','chest')) for w in weights])
    amplitude=(.0015+.003*torso)*np.clip((1.42-z)/.035,0,1)*np.clip((z-.94)/.035,0,1)
    for i in inside:ob.data.vertices[i].co=q[i]+normals[i]*amplitude[i]
    basis=ob.shape_key_add(name='Fabric rest ease')
    coords=np.array([tuple(v.co) for v in basis.data],float)
    keys={}
    for label,side in [('raise_L',1),('raise_R',-1),('sway',0)]:
        key=ob.shape_key_add(name=label);key.slider_min=-1;key.slider_max=1
        if side:
            # Raised sleeve produces diagonal tension creases from the armpit.
            mask=np.exp(-((x-side*.19)/.16)**2-((z-1.245)/.12)**2)*np.clip(side*x/.06,0,1)
            wave=np.sin(74*(z-.62*side*x)+13*y)
            shift=.0030*mask*wave
        else:
            mask=np.exp(-((z-1.04)/.09)**2)*torso
            shift=.0035*mask*np.sin(63*z+10*x+12*y)
        for i in inside:key.data[i].co=coords[i]+normals[i]*shift[i]
        keys[label]=key
    return keys

def drive(keys,pose,progress,velocity=0.):
    if not keys:return
    p=pose[0]
    for side in ('L','R'):
        a,b=p['upper_arm.'+side];angle=float(np.clip(1+(K.unit(b-a)@K.UP),0,1))
        keys['raise_'+side].value=angle
    keys['sway'].value=float(np.clip(.25*progress+.25*velocity,-1,1))
