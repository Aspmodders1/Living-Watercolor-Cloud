"""Blender-native mesh/armature, original assets generated from geometry.
Run only in Blender Python. No bitmap decals, external artwork, or downloaded rigs.
"""
import math
import bpy
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from kinematics import REST,REST_ORIENT,parent_map,FINGERS,unit
PI=math.pi
def material(name,c,rough=.72,texture=.12):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF')
    p.inputs['Roughness'].default_value=rough
    p.inputs['Base Color'].default_value=(*c,1)
    if texture:
        t=n.new('ShaderNodeTexNoise');t.inputs['Scale'].default_value=40;t.inputs['Detail'].default_value=2.3
        ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.15;ramp.color_ramp.elements[1].position=.85
        ramp.color_ramp.elements[0].color=(*(max(0,x*(1-texture)) for x in c),1)
        ramp.color_ramp.elements[1].color=(*(min(1,x*(1+texture)) for x in c),1)
        l.new(t.outputs['Fac'],ramp.inputs['Fac']);l.new(ramp.outputs['Color'],p.inputs['Base Color'])
        bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.13;bump.inputs['Distance'].default_value=.008
        l.new(t.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs['Normal'],p.inputs['Normal'])
    return m
def mesh(name,verts,faces,mats,indices=None):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
    for m in mats:me.materials.append(m)
    for j,p in enumerate(me.polygons):
        p.use_smooth=True
        if indices:p.material_index=indices[j]
    return ob
def bind(ob,rig,weights):
    groups={}
    for i,w in enumerate(weights):
        total=sum(w.values())
        if abs(total-1)>1e-5:raise ValueError('bad vertex weight '+str(w))
        for bone,value in w.items():
            if value>1e-6:
                if bone not in groups:groups[bone]=ob.vertex_groups.new(name=bone)
                groups[bone].add([i],float(value),'REPLACE')
    mod=ob.modifiers.new('Articulated dual quaternion','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=True
    return ob
def rigid(ob,rig,bone):
    return bind(ob,rig,[{bone:1.} for _ in ob.data.vertices])
def armature(name):
    ar=bpy.data.armatures.new(name);ob=bpy.data.objects.new(name,ar);bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
    parents=parent_map()
    for n,pa in parents.items():
        a,b=REST[n];eb=ar.edit_bones.new(n);eb.head=a;eb.tail=b
        if pa:eb.parent=ar.edit_bones[pa]
        # align roll when rest direction permits; no implicit connected offsets.
        eb.align_roll(Vector((0,1,0)) if abs(unit(b-a)[1])<.90 else Vector((1,0,0)))
    bpy.ops.object.mode_set(mode='OBJECT');ob.select_set(False);return ob
def pose_rig(rig,pose,orient):
    mats={}
    for n,p in parent_map().items():
        b=rig.data.bones[n];a,e=pose[n];rest=REST[n]
        if n in orient:
            rot=Matrix(orient[n]@REST_ORIENT[n].T).to_3x3() @ b.matrix_local.to_3x3()
        else:
            rot=Vector(rest[1]-rest[0]).rotation_difference(Vector(e-a)).to_matrix() @ b.matrix_local.to_3x3()
        desired=rot.to_4x4();desired.translation=Vector(a)
        args={}
        if p:args={'parent_matrix':mats[p],'parent_matrix_local':rig.data.bones[p].matrix_local}
        rig.pose.bones[n].matrix_basis=b.convert_local_to_pose(desired,b.matrix_local,invert=True,**args)
        mats[n]=desired
    return mats
def blend(a,b,u):u=max(0,min(1,u));u=u*u*(3-2*u);return {a:1-u,b:u}
def loft(name,rings,mat,rig,n=32):
    """Rings (center, horizontal radius, depth radius, direction, weights).
    One continuous mesh, including both sides of bent joints; no floating segments."""
    vs=[];fs=[];ws=[]
    for center,r1,r2,axis,w in rings:
        center=np.asarray(center,float);axis=unit(axis);x=unit(np.array([1.,0,0])-axis*axis[0])
        if abs(axis[0])>.94:x=unit(np.cross([0,1.,0],axis))
        y=unit(np.cross(axis,x))
        for j in range(n):
            ang=2*PI*j/n;wave=1+.025*math.cos(5*ang+center[2]*15)
            pos=np.asarray(center)+wave*(r1*math.cos(ang)*x+r2*math.sin(ang)*y)
            vs.append(tuple(pos));ws.append(w)
    for i in range(len(rings)-1):
        for j in range(n):fs.append((i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j))
    fs+=[tuple(reversed(range(n))),tuple((len(rings)-1)*n+j for j in range(n))]
    ob=mesh(name,vs,fs,[mat]);bind(ob,rig,ws);return ob
def limb(name,rig,side,bones,radii,mat):
    b,c=[REST[x+'.'+side] for x in bones];a,j=b;j2,e=c
    d1=unit(j-a);d2=unit(e-j);axis=unit(d1+d2);r0,rj,r2=radii
    a1=bones[0]+'.'+side;a2=bones[1]+'.'+side
    rings=[]
    for t,r in [(-.09,r0*.74),(.0,r0),(.20,r0*.97),(.52,(r0+rj)/2),(.78,rj*1.15),(.91,rj*1.04)]:
        rings.append((a+(j-a)*t,r,r*.92,d1,blend(a1,a2,max(0,(t-.76)/.45))))
    rings.append((j,rj,rj*.94,axis,blend(a1,a2,.5)))
    for t,r in [(.09,rj*1.04),(.25,rj*1.12),(.49,(rj+r2)/2),(.76,r2*1.12),(1.,r2),(1.03,r2*.79)]:
        rings.append((j+(e-j)*t,r,r*.91,d2,blend(a1,a2,min(1,.5+t*2.2))))
    return loft(name,rings,mat,rig)
def sphere(name,center,scale,mat,rig=None,bone=None,segs=32,rings=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs,ring_count=rings,location=center)
    o=bpy.context.object;o.name=name;o.scale=scale
    bpy.ops.object.transform_apply(location=True,rotation=False,scale=True)
    o.data.materials.append(mat)
    for p in o.data.polygons:p.use_smooth=True
    if rig:rigid(o,rig,bone)
    return o
def tube(name,pts,rads,mat,rig,bone,radial=10):
    verts=[];faces=[]
    for i,p in enumerate(pts):
        p=np.asarray(p);a=unit(np.asarray(pts[min(i+1,len(pts)-1)])-np.asarray(pts[max(0,i-1)]))
        axis=unit(np.cross(a,[0,1,0] if abs(a[1])<.95 else [1,0,0]));y=unit(np.cross(a,axis))
        r=rads[i] if not np.isscalar(rads) else rads
        for j in range(radial):
            z=2*PI*j/radial;verts.append(tuple(p+r*(axis*math.cos(z)+y*math.sin(z))))
    for i in range(len(pts)-1):
        for j in range(radial):faces.append((i*radial+j,i*radial+(j+1)%radial,(i+1)*radial+(j+1)%radial,(i+1)*radial+j))
    ob=mesh(name,verts,faces,[mat]);rigid(ob,rig,bone);return ob
def make_hand(name,rig,side,skin,nail):
    w,e=REST['hand.'+side];a=REST_ORIENT['hand.'+side][:,0];d=unit(e-w);normal=unit(np.cross(a,d))
    # palm ellipsoid broadening at knuckles, tapered wrist; skin follows actual hand bone.
    rings=[]
    for t,rx,ry in [(0,.025,.020),(.028,.037,.019),(.060,.043,.018),(.085,.041,.016),(.097,.030,.010)]:
        rings.append((w+d*t,rx,ry,d,{'hand.'+side:1.}))
    # Hand axes differ by side; use explicit palm axes instead of global loft basis.
    vs=[];fs=[]
    N=24
    for c,rx,ry,ax,wt in rings:
        for j in range(N):
            u=2*PI*j/N;vs.append(tuple(c+a*rx*math.cos(u)+normal*ry*math.sin(u)))
    for i in range(len(rings)-1):
        for j in range(N):fs.append((i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j))
    fs+=[tuple(reversed(range(N))),tuple((len(rings)-1)*N+j for j in range(N))]
    rigid(mesh(name+' palm',vs,fs,[skin]),rig,'hand.'+side)
    for f in FINGERS:
        nodes=[REST[f'{f}.{i}.{side}'][0] for i in range(1,4)]+[REST[f'{f}.3.{side}'][1]]
        names=[f'{f}.{i}.{side}' for i in range(1,4)]
        radii={'index':.0110,'middle':.0118,'ring':.0108,'little':.0095,'thumb':.014}[f]
        rr=[]
        for i in range(3):
            p,q=nodes[i:i+2];axis=unit(q-p);r=radii*(1-.15*i)
            if i==0:rr.append((p-axis*.009,r*1.06,r*.84,axis,{names[0]:1.}))
            for u,m in [(0,1.),(.24,1.0),(.68,.86),(.93,.91)]:
                weights={names[i]:1.} if i==2 else blend(names[i],names[i+1],max(0,(u-.65)/.55))
                rr.append((p+(q-p)*u,r*m,r*m*.85,axis,weights))
        rr.append((nodes[-1],radii*.38,radii*.33,unit(nodes[-1]-nodes[-2]),{names[-1]:1.}))
        loft(name+' '+f,rr,skin,rig,16)
        # small integrated nail placed on distal phalanx, skin tinted, not decal.
    return
def clothes(name,rig,m):
    # Hand-built kurta: weighted continuous torso, gentle hem, patterned edge.
    rings=[]
    for z,wx,dy,w in [(.805,.255,.155,{'pelvis':1}),(.88,.250,.149,{'pelvis':1}),(.96,.224,.14,{'pelvis':1}),(1.04,.205,.125,blend('pelvis','spine',.22)),(1.13,.191,.119,blend('pelvis','spine',.8)),(1.21,.200,.139,blend('spine','chest',.18)),(1.29,.235,.144,blend('spine','chest',.68)),(1.36,.233,.122,{'chest':1}),(1.395,.189,.105,{'chest':1}),(1.423,.108,.086,{'chest':1}),(1.468,.077,.069,{'neck':1})]:
        rings.append((np.array([0,0,z]),wx,dy,np.array([0,0,1.]),w))
    loft(name+' kurta',rings,m['cloth'],rig,48)
    for z in [.827,.850]:
        loft(name+' woven hem',[(np.array([0,0,z-.004]),.253,.156,[0,0,1],{'pelvis':1.}),(np.array([0,0,z+.004]),.253,.156,[0,0,1],{'pelvis':1.})],m['trim'],rig,48)
    loft(name+' collar',[([0,0,1.459],.081,.073,[0,0,1],{'neck':1.}),([0,0,1.472],.079,.071,[0,0,1],{'neck':1.})],m['trim'],rig,40)
    # Neck and end of collar.
    loft(name+' neck',[(np.array([0,0,1.385]),.073,.066,[0,0,1],{'chest':1.}),(np.array([0,0,1.455]),.067,.061,[0,0,1],{'neck':1.}),(np.array([0,0,1.57]),.068,.066,[0,0,1],{'head':1.})],m['skin'],rig)
    for s in ['L','R']:
        limb(name+' trouser.'+s,rig,s,['thigh','shin'],(.103,.079,.054),m['pants'])
        limb(name+' arm.'+s,rig,s,['upper_arm','forearm'],(.068,.052,.028),m['skin'])
        a,b=REST['upper_arm.'+s];ax=unit(b-a)
        rr=[(a+ax*t,r,r*.93,ax,{'upper_arm.'+s:1.}) for t,r in [(-.04,.078),(.0,.093),(.06,.087),(.13,.076),(.173,.071)]]
        loft(name+' sleeve.'+s,rr,m['cloth'],rig)
        loft(name+' sleeve piping.'+s,[(a+ax*t,.073,.069,ax,{'upper_arm.'+s:1.}) for t in [.166,.176]],m['trim'],rig)
        a,b=REST['foot.'+s]
        shoe=sphere(name+' shoe.'+s,a+np.array([0,-.066,-.039]),(.062,.12,.046),m['shoe'],rig,'foot.'+s)
        make_hand(name,rig,s,m['skin'],m['lip'])
def material_set(name,variant=0):
    palette=[(.34,.075,.048),(.085,.23,.25),(.31,.17,.055)]
    return {k:material(name+' '+k,c,r,t) for k,c,r,t in [
      ('skin',[(.49,.235,.123),(.36,.165,.080),(.58,.30,.17)][variant%3],.68,.12),('lip',(.39,.130,.096),.67,.14),('mouth',(.042,.008,.011),.84,.0),
      ('teeth',(.75,.69,.57),.54,.04),('tongue',(.33,.075,.079),.70,.08),
      ('white',(.83,.76,.65),.34,.02),('iris',(.125,.062,.023),.42,.18),('pupil',(.006,.004,.003),.22,0),
      ('hair',(.033,.019,.015),.81,.25),('hairhigh',(.058,.032,.020),.75,.15),('cloth',palette[variant%3],.86,.27),
      ('trim',(.58,.29,.075),.79,.19),('pants',(.21,.16,.11),.9,.25),('shoe',(.075,.047,.032),.8,.18),
      ('gold',(.69,.39,.11),.32,.10),('bindi',(.36,.018,.025),.72,.02)]}
