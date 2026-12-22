"""Opt-in original art refinement layered over V19, without replacing the rig."""
import math
import numpy as np
from rig_mesh import material, mesh, rigid, bind, sphere, tube
from face_rig import Z,surface
from acting_v21 import secondary_motion
PI=math.pi

def scalp_point(a,u,offset=0.):
    c=math.cos(a)
    front=max(0,c);back=max(0,-c)
    near_part=math.atan2(math.sin(a-.25),math.cos(a-.25))
    edge=.043+.095*front**1.2-.145*back**1.2+.026*math.exp(-(near_part/.50)**2)*front
    z=.213+u*(edge-.213)
    q=surface(a,z).copy()
    # Use the actual sculpted head surface, rather than a mismatched ellipsoid.
    thickness=.005+.014*math.sin(PI*(.10+.78*u))+.0015*math.cos(8*a+5*u)
    q[0]+=(thickness+offset)*math.sin(a)
    q[1]-=(thickness+offset)*math.cos(a)
    q[2]+=.010*(1-u)
    return q

def make_hair_v21(name,rig,m,variant=0):
    N=96;K=30
    vs=[scalp_point(2*PI*j/N,i/K) for i in range(K+1) for j in range(N)]
    fs=[(i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j) for i in range(K) for j in range(N)]
    fs.append(tuple(reversed(range(N))))
    cap=rigid(mesh(name+' fitted V21 scalp',vs,fs,[m['hair']]),rig,'head')
    # Fine sculpted sweeping ridges, attached to the fitted cap. No floating
    # bulky paired locks, and no exposed crown gap.
    for j in range(32):
        a=2*PI*j/32
        pts=[]
        for i in range(25):
            u=.08+.90*i/24
            sweep=.92*(1-u)*math.sin(a-.25)
            pts.append(scalp_point(a+sweep,u,-.0016))
        tube(name+' combed ridge',pts,[.0007+.0021*math.sin(PI*i/24)**.7 for i in range(25)],m['hairhigh'] if j%7==0 else m['hair'],rig,'head',radial=6)
    # Overlapping fine swept panels across the forehead, rooted on the cap.
    # Their depth follows scalp curvature; they are not detached sausages.
    for side in (-1,1):
        for j in range(4):
            pts=[]
            for i in range(26):
                u=i/25
                a=.24+side*(.12+.98*u)+.06*(j-1.5)
                down=.32+.62*u+.025*(j-1.5)
                pts.append(scalp_point(a,down,.001))
            tube(name+' soft side sweep',pts,[.002+.004*math.sin(PI*i/25)**.7 for i in range(26)],m['hair'],rig,'head',radial=8)
    dynamics=[]
    for side in (-1,1):
        # A tapered lock at the temple with restrained tip follow-through.
        a=side*1.48
        root=scalp_point(a,.85,.001)
        pts=[root+np.array([side*.003*math.sin(PI*i/23),.025*(i/23),-.061*(i/23)]) for i in range(24)]
        lock=tube(name+' temple lock',pts,[.0038*(1-i/24)+.0009 for i in range(24)],m['hair'],rig,'head',radial=8)
        lock.shape_key_add(name='Basis');key=lock.shape_key_add(name='Tip follow-through');key.slider_min=-1;key.slider_max=1
        for i,v in enumerate(key.data):
            u=(i//8)/23
            v.co.y+=.004*u*u
        dynamics.append(key)
    bz=Z+(.052 if variant==1 else -.052);by=.142
    sphere(name+' sculpted bun',(0,by,bz),(.092,.087,.089),m['hair'],rig,'head')
    for j in range(10):
        a=j*2*PI/10
        pts=[(.081*math.sin(a+i*.12),by+.056*math.sin(PI*i/30),bz+.079*math.cos(a+i*.12)) for i in range(31)]
        tube(name+' bun ridge',pts,.005,m['hairhigh'] if j%5==0 else m['hair'],rig,'head',radial=6)
    return cap,dynamics

def textile(name,rig,m):
    """Add fabric-specific detail while retaining all original body weights."""
    cloth=m['cloth'];nodes=cloth.node_tree.nodes;links=cloth.node_tree.links
    p=nodes.get('Principled BSDF')
    # Fine woven surface. Noise-to-colour from the original fabric stays.
    tex=nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=140
    tex.inputs['Detail'].default_value=2.
    bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.24;bump.inputs['Distance'].default_value=.003
    links.new(tex.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],p.inputs['Normal'])
    if 'Sheen Weight' in p.inputs:p.inputs['Sheen Weight'].default_value=.18
    # A small woven front placket; its weights are copied from the original
    # torso rings, so it follows existing chest/spine motion.
    import bpy
    torso=bpy.data.objects[name+' kurta']
    rings=[6,7,8,9];verts=[];weights=[]
    for r in rings:
        row=list(torso.data.vertices)[r*48:(r+1)*48]
        v=min(row,key=lambda a:a.co.y)
        w={torso.vertex_groups[g.group].name:g.weight for g in v.groups}
        for x in (-.011,.011):
            verts.append((x,float(v.co.y)-.003,float(v.co.z)))
            weights.append(w.copy())
    faces=[(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(rings)-1)]
    seam=material(name+' placket cloth',tuple(c*.69 for c in cloth.diffuse_color[:3]),.86,.13)
    bind(mesh(name+' woven placket',verts,faces,[seam]),rig,weights)
    for r in (0,1,2):
        x,y,z=verts[2*r]
        button=sphere(name+' placket button',(0,y-.003,z),(.005,.0028,.005),m['trim'],segs=16,rings=10)
        bind(button,rig,[weights[2*r].copy() for _ in button.data.vertices])
    # Apply matching restrained hem movement to the kurta and its trim.
    dynamics=[]
    for ob in [torso]+[o for o in bpy.data.objects if o.name.startswith(name+' woven hem')]:
        ob.shape_key_add(name='Basis');key=ob.shape_key_add(name='Hem follow-through');key.slider_min=-1;key.slider_max=1
        for i,v in enumerate(key.data):
            x,y,z=v.co
            u=max(0.,min(1.,(1.01-z)/.21))
            v.co.x+=.005*u*u
            v.co.y+=.0035*u*u*math.sin(9*x)
        dynamics.append(key)
    return dynamics

def apply_secondary(face,action,t):
    cloth,hair=secondary_motion(action,t)
    for key in face.get('cloth_secondary',[]):key.value=cloth
    for key in face.get('hair_secondary',[]):key.value=hair
