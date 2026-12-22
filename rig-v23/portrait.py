"""V23 experimental realistic head on the verified original rig.
CC0 MakeHuman-derived anatomy, independent materials, hair, scene and acting."""
import os,sys,json,math,argparse
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rig-v19'))
from rig_mesh import mesh,rigid,bind,sphere,armature,clothes,material,material_set,pose_rig
from art_v21 import textile
from demo import scene_setup,cube,camera,hide
from art_v22 import set_refinement,material_refinement,sculpt_character
from speech import Speech
from acting_v21 import speech_act,reaction
from acting_v22 import performance
import kinematics as K
D=json.loads((HERE/'assets/anaya-head.json').read_text())
VERT=np.array(D['verts'],float)+[0,0,.055]
# Fit the bottom of the licensed neck into the original fitted collar.
# Above the jaw this is the untouched anatomical surface.
for i,(x,y,z) in enumerate(VERT):
    u=float(np.clip((1.515-z)/.037,0,1));u=u*u*(3-2*u)
    VERT[i,0]=x*(1-.24*u);VERT[i,1]=y*(1-.32*u)
FACES=D['faces']
def gauss(x,z,cx,cz,sx,sz):return math.exp(-((x-cx)/sx)**2-((z-cz)/sz)**2)
def skin_material(name):
    m=material(name,(.29,.139,.077),.59,0)
    p=m.node_tree.nodes.get('Principled BSDF');n=m.node_tree.nodes;l=m.node_tree.links
    if 'Subsurface Weight' in p.inputs:p.inputs['Subsurface Weight'].default_value=.032
    if 'Subsurface Scale' in p.inputs:p.inputs['Subsurface Scale'].default_value=.012
    if 'Specular IOR Level' in p.inputs:p.inputs['Specular IOR Level'].default_value=.31
    attr=n.new('ShaderNodeVertexColor');attr.layer_name='pigment'
    noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=190;noise.inputs['Detail'].default_value=2.
    bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.11;bump.inputs['Distance'].default_value=.0015
    l.new(noise.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs['Normal'],p.inputs['Normal'])
    l.new(attr.outputs['Color'],p.inputs['Base Color'])
    return m
def add_head(rig):
    skin=skin_material('Anaya realistic skin')
    ob=mesh('Anaya CC0 sculpted head and neck',VERT,FACES,[skin])
    weights=[]
    for x,y,z in VERT:
        # Front chin/lips must follow head, while neck root follows the neck.
        t=float(np.clip((z-1.461)/.089,0,1));t=t*t*(3-2*t)
        if y<-.060 and z>1.49:t=1.
        weights.append({'head':t,'neck':1-t})
    bind(ob,rig,weights)
    col=ob.data.color_attributes.new(name='pigment',type='FLOAT_COLOR',domain='POINT')
    for i,(x,y,z) in enumerate(VERT):
        front=float(np.clip((-y-.05)/.065,0,1))
        c=np.array([.29,.139,.077])
        # Layered warm cheek, soft orbital tint, subtle deep lip pigment.
        cheeks=front*(gauss(x,z,.071,1.610,.048,.040)+gauss(x,z,-.071,1.610,.048,.040))
        lips=front*gauss(x,z,0,1.554,.052,.013)
        brows=front*(gauss(x,z,.045,1.685,.038,.008)+gauss(x,z,-.045,1.685,.038,.008))
        eye=front*(gauss(x,z,.045,1.653,.028,.014)+gauss(x,z,-.045,1.653,.028,.014))
        under=front*gauss(x,z,0,1.54,.055,.009)
        c+=cheeks*np.array([.050,-.009,-.004]);c=(1-.52*lips)*c+.52*lips*np.array([.23,.064,.045])
        c=(1-.77*brows)*c+.77*brows*np.array([.043,.021,.013]);c*=1-.12*eye-.05*under
        grain=1+.027*math.sin(x*733+z*199)*math.cos(z*421+y*213)
        col.data[i].color=(*np.clip(c*grain,0,1),1)
    ob.shape_key_add(name='Basis')
    keys={}
    for name,ds in D['deltas'].items():
        key=ob.shape_key_add(name=name);key.slider_min=0;key.slider_max=1
        for i,dx,dy,dz in ds:key.data[i].co=(VERT[i]+[dx,dy,dz])
        keys[name]=key
    sub=ob.modifiers.new('Sculpt subdivision','SUBSURF');sub.levels=1;sub.render_levels=2
    return ob,keys

def iris_patch(name,ec,rad,r,offset,mat,rig):
    N=48;R=5;vs=[tuple(ec+[0,-rad[1]-offset,0])];fs=[]
    for i in range(1,R+1):
        for j in range(N):
            a=2*math.pi*j/N;dx=r*i/R*math.cos(a);dz=r*i/R*math.sin(a)
            y=ec[1]-rad[1]*math.sqrt(max(.001,1-(dx/rad[0])**2-(dz/rad[2])**2))-offset
            vs.append((ec[0]+dx,y,ec[2]+dz))
    for j in range(N):fs.append((0,1+j,1+(j+1)%N))
    for i in range(R-1):
        a=1+i*N;b=a+N
        for j in range(N):fs.append((a+j,b+j,b+(j+1)%N,a+(j+1)%N))
    ob=rigid(mesh(name,vs,fs,[mat]),rig,'head')
    return ob,np.array(vs)
def add_eyes(rig):
    white=material('Warm wet sclera',(.68,.65,.60),.25,0)
    iris=material('Hazel brown iris',(.105,.062,.027),.37,.20)
    dark=material('Dark limbal ring',(.037,.027,.019),.35,0)
    pupil=material('Pupil',(.004,.003,.002),.22,0)
    eyes=[]
    for name,e in D['eyes'].items():
        ec=np.array(e['center'])+[0,0,.055];rad=np.array(e['radii'])*.985
        sphere(name+' globe',ec,rad,white,rig,'head',48,32)
        patches=[]
        for n,r,offset,m in [('limbal',.0105,.00025,dark),('iris',.0094,.00040,iris),('pupil',.0041,.00058,pupil)]:
            obj,coords=iris_patch(name+n,ec,rad,r,offset,m,rig)
            patches.append((obj,coords,offset))
        eyes.append((ec,rad,patches))
    return eyes
def add_hair(rig):
    # Original asymmetric side part and tied low bun, built from real volume
    # and thin sculpted strands fitted to the CC0 head rather than a sticker.
    bvh=BVHTree.FromPolygons([Vector(p) for p in VERT],FACES,all_triangles=False)
    c=Vector((0,-.002,1.674));rng=np.random.default_rng(153)
    hm=material('dark espresso hair',(.018,.009,.005),.69,.12)
    hl=material('warm hair fibres',(.032,.015,.007),.70,.10)
    def edge(a):
        front=max(0,math.cos(a));back=max(0,-math.cos(a))
        return 1.53-.48*front**1.4+.58*back**1.25+.135*math.sin(a)*front+.026*math.cos(a*8)*front
    def point(a,u,extra=0.):
        t=.028+(edge(a)-.028)*u
        dr=Vector((math.sin(t)*math.sin(a),-math.sin(t)*math.cos(a),math.cos(t)))
        hit,_,_,dist=bvh.ray_cast(c,dr,.5)
        if hit is None:hit=c+dr*.112
        volume=.003+.013*math.sin(math.pi*(.05+.93*u))
        return np.array(hit+dr*(volume+extra))
    N=112;R=38
    vs=[point(2*math.pi*j/N,k/R) for k in range(R+1) for j in range(N)]
    fs=[(i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j) for i in range(R) for j in range(N)]
    fs.append(tuple(reversed(range(N))))
    cap=rigid(mesh('Anaya fitted hair volume',vs,fs,[hm]),rig,'head')
    # Hundreds of slim 3D fibre paths, with coherent flow and variation.
    verts=[];faces=[];mi=[]
    def strand(pts,width,idx):
        n=len(pts);start=len(verts)
        for j,p in enumerate(pts):
            a=np.asarray(pts[min(j+1,n-1)])-np.asarray(pts[max(0,j-1)])
            a/=max(1e-8,np.linalg.norm(a));b=np.cross(a,[0,0,1] if abs(a[2])<.95 else [0,1,0]);b/=max(1e-8,np.linalg.norm(b));d=np.cross(a,b)
            radius=width*(.40+.60*math.sin(math.pi*j/(n-1))**.5)
            for k in range(5):verts.append(p+radius*(b*math.cos(2*math.pi*k/5)+d*math.sin(2*math.pi*k/5)))
        for j in range(n-1):
            for k in range(5):faces.append((start+j*5+k,start+j*5+(k+1)%5,start+(j+1)*5+(k+1)%5,start+(j+1)*5+k));mi.append(idx)
    for j in range(250):
        a=2*math.pi*j/250+rng.uniform(-.015,.015);pts=[]
        for i in range(30):
            u=.065+.925*i/29;sweep=1.04*(1-u)*math.sin(a-.30)
            pts.append(point(a+sweep,u,.0005+rng.uniform(-.00025,.00025)))
        strand(pts,rng.uniform(.00055,.00135),int(j%6==0))
    # Parted sweep along the front, not the reference character's hairstyle.
    for s in (-1,1):
        for j in range(34):
            pts=[]
            for i in range(28):
                u=i/27;a=.22+s*(.14+1.37*u)+.012*(j-17);down=.33+.59*u+.0015*(j-17)
                pts.append(point(a,down,.002+.0005*math.sin(math.pi*u)))
            strand(pts,.0009+(j%3)*.00015,int(j%9==0))
    bz=1.609;by=.15
    sphere('Anaya tied low chignon',(0,by,bz),(.066,.065,.058),hm,rig,'head',48,32)
    for j in range(46):
        a=2*math.pi*j/46;pts=[np.array([.060*math.sin(a+i*.09),by+.038*math.sin(math.pi*i/25),bz+.053*math.cos(a+i*.09)]) for i in range(26)]
        strand(pts,.0009,int(j%8==0))
    # Curved temple tendrils and fine flyaways break the perfectly round cap silhouette.
    for side in (-1,1):
        for j in range(18):
            root=point(side*(1.25+.012*j),.91,.001)
            pts=[]
            for i in range(30):
                u=i/29;pts.append(root+np.array([side*(.005*u+.012*math.sin(math.pi*u)),.010*u,-(.055+.021*(j/18))*u]))
            strand(pts,.00065+(j%4)*.00018,int(j%7==0))
    fibres=rigid(mesh('Anaya sculpted individual fibres',verts,faces,[hm,hl],mi),rig,'head')
    return cap,fibres

def add_brows(rig):
    bvh=BVHTree.FromPolygons([Vector(p) for p in VERT],FACES,all_triangles=False)
    mat=material('Natural brows',(.026,.013,.008),.72,.08)
    result=[]
    for side in (-1,1):
        cu=bpy.data.curves.new('Individual eyebrow hairs','CURVE');cu.dimensions='3D';cu.resolution_u=1;cu.bevel_depth=.00065;cu.bevel_resolution=1
        for j in range(43):
            u=j/42;x=side*(.015+.063*u);zc=1.680+.012*math.sin(math.pi*u)-.003*u
            # Small hairs rise diagonally, each point projected on the actual skin.
            sp=cu.splines.new('POLY');sp.points.add(3)
            for k in range(4):
                t=k/3;xx=x+side*(.006*t);zz=zc+(.0055-.002*u)*t-.002*(j%3)
                hit,_,_,_=bvh.ray_cast(Vector((xx,-.4,zz)),Vector((0,1,0)),.6)
                if hit is None:hit=Vector((xx,-.12,zz))
                hit.y-=.0013
                sp.points[k].co=(*hit,1)
                sp.points[k].radius=.85-.50*t
        ob=bpy.data.objects.new('Anaya left brow' if side>0 else 'Anaya right brow',cu);bpy.context.collection.objects.link(ob);cu.materials.append(mat)
        bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.convert(target='MESH');ob=bpy.context.object;ob.select_set(False)
        rigid(ob,rig,'head')
        result.append((side,ob,np.array([v.co[:] for v in ob.data.vertices])))
    return result

def add_oral(rig):
    # Original real 3D inner teeth and tongue behind the licensed lip mesh.
    enamel=material('Warm tooth enamel',(.69,.61,.49),.46,.035)
    tongue=material('Tongue muted rose',(.25,.065,.062),.63,.07)
    lower=[]
    for j in range(8):
        x=(j-3.5)*.0068;y=-.123+abs(x)*.19
        sphere('Upper tooth '+str(j),(x,y,1.554),(.0038,.0038,.0055),enamel,rig,'head',16,10)
        o=sphere('Lower tooth '+str(j),(x,y+.005,1.5475),(.0036,.0038,.0042),enamel,rig,'head',16,10)
        lower.append((o,np.array([v.co[:] for v in o.data.vertices])))
    o=sphere('Inner tongue',(0,-.111,1.536),(.021,.016,.006),tongue,rig,'head',24,16)
    return lower,(o,np.array([v.co[:] for v in o.data.vertices]))

def set_expression(keys,eyes,shape,closure,emo,gaze,nuance,blink,brows,oral,tongue):
    op,rd,wd=np.clip(shape,0,1);seal=float(np.clip(closure,0,1));op*=1-seal;rd*=1-seal
    smile,sad,brow,cheek,fear=emo;asym,inner=nuance
    vals={'jaw':op*.85,'round':rd*.80,'wide':wd*.70,'press':seal*.30,'smile':smile*.65*(1-rd*.65),'sad':sad*.35,
          'browL':brow*.58+max(0,asym)*.3,'browR':brow*.58+max(0,-asym)*.3,
          'innerL':inner*.5,'innerR':inner*.5,
          'blinkL':blink,'blinkR':blink,'wideL':fear*.4*(1-blink),'wideR':fear*.4*(1-blink),
          'squintL':smile*.24*(1-blink),'squintR':smile*.24*(1-blink)}
    for k,v in vals.items():keys[k].value=float(np.clip(v,0,1))
    lowers,lingual=oral
    for ob,basis in lowers:
        q=basis.copy();q[:,2]-=.030*op;q[:,1]+=.004*op
        ob.data.vertices.foreach_set('co',q.astype(np.float32).ravel());ob.data.update()
    ob,base=lingual;q=base.copy();q[:,2]+=.007*tongue-.030*op;q[:,1]-=.005*tongue
    ob.data.vertices.foreach_set('co',q.astype(np.float32).ravel());ob.data.update()
    for side,ob,base in brows:
        q=base.copy();q[:,2]+=.005*(brow+.25*side*asym)+.003*inner*np.exp(-((q[:,0]-side*.022)/.024)**2)
        ob.data.vertices.foreach_set('co',q.astype(np.float32).ravel());ob.data.update()
    gx,gz=np.asarray(gaze)*.55
    for ec,rad,patches in eyes:
        for ob,basis,offset in patches:
            q=basis.copy();q[:,0]+=gx;q[:,2]+=gz
            q[:,1]=ec[1]-rad[1]*np.sqrt(np.maximum(.006,1-((q[:,0]-ec[0])/rad[0])**2-((q[:,2]-ec[2])/rad[2])**2))-offset
            ob.data.vertices.foreach_set('co',q.astype(np.float32).ravel());ob.data.update()

def set_room(scene,cam):
    # An original nighttime reading room: no aircraft or characters from
    # the reference. Strong warm/cool contrast, foreground/background depth.
    set_refinement(scene)
    wood=material('Aged teak bookcase',(.10,.052,.028),.77,.12)
    gold=material('Warm brass',(.44,.25,.10),.42,.04)
    bookm=[material('Book linen '+str(i),c,.84,.16) for i,c in enumerate([(.13,.24,.23),(.28,.12,.07),(.42,.32,.15),(.20,.13,.20),(.16,.17,.20)])]
    for x in (-1.00,1.05):
        cube('bookcase upright',(x,2.82,1.4),(.065,.31,2.57),wood,.008)
    for h in (.66,1.29,1.92,2.52):
        cube('bookcase shelf',(.02,2.82,h),(2.12,.31,.056),wood,.008)
        for j in range(13):
            x=-.89+j*.139;ht=.19+.085*((j*7)%5)/4
            cube('clothbound book',(x,2.75,h+.029+ht/2),(.095+.008*(j%3),.19,ht),bookm[(j+round(h*10))%5],.008)
    # Visible amber practical fixture and shaded wall, held behind character.
    cube('sconce plate',(-1.52,2.68,1.87),(.12,.05,.25),gold,.018)
    lamp=material('Amber practical lamp',(.75,.33,.08),.5,0);p=lamp.node_tree.nodes.get('Principled BSDF')
    if 'Emission Color' in p.inputs:p.inputs['Emission Color'].default_value=(1,.40,.09,1);p.inputs['Emission Strength'].default_value=2.2
    sphere('Amber glass shade',(-1.52,2.55,1.91),(.14,.08,.19),lamp)
    for name,loc,color,energy,sz in [('Portrait warm key',(-2.3,-2.7,3.0),(1,.79,.61),265,2.2),('Portrait blue fill',(2.0,-1.1,2.4),(.56,.72,1),80,2.4),('Portrait gold rim',(.7,2.2,2.8),(1,.55,.24),165,1.6)]:
        d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.color=color;d.shape='DISK';d.size=sz;o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector((0,0,1.62))-o.location).to_track_quat('-Z','Y').to_euler()
    for name in ['warm window key','cool fill','rear rim']:
        o=bpy.data.objects.get(name)
        if o:o.data.energy*=.16
    scene.world.color=(.025,.025,.025)
    scene.view_settings.exposure=-.25
    cam.data.dof.use_dof=True;cam.data.dof.aperture_fstop=4.0

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--mode',choices=['still','dialogue'],default='still');p.add_argument('--time',type=float,default=.4);p.add_argument('--width',type=int,default=360);p.add_argument('--height',type=int,default=640);p.add_argument('--samples',type=int,default=16);p.add_argument('--fps',type=int,default=30)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    scene,cam,table,chair,cup=scene_setup(args.width,args.height,args.samples,True,True)
    hide(table+chair+[cup],True);set_room(scene,cam)
    rig=armature('V23 original skeleton');m=material_set('Anaya',1);material_refinement(m)
    # Muted dark woven garment; avoid the bright toy-like shoulder volumes.
    m['cloth']=material('Anaya deep blue-green wool',(.027,.082,.082),.88,.18)
    m['trim']=material('Anaya muted collar trim',(.17,.11,.062),.83,.11)
    before=set(bpy.data.objects)
    clothes('Anaya',rig,m);bpy.data.objects['Anaya neck'].hide_render=True
    body=[o for o in bpy.data.objects if o not in before]
    sculpt_character('Anaya',{},body)
    textile('Anaya',rig,m)
    for ob in bpy.data.objects:
        if ob.name.startswith(('Anaya woven placket','Anaya placket button','Anaya sleeve piping','Anaya woven hem')):ob.hide_render=True
        if ob.name in ('Anaya kurta','Anaya sleeve.L','Anaya sleeve.R','Anaya collar'):
            smooth=ob.modifiers.new('Rounded cloth silhouette','SUBSURF');smooth.levels=1;smooth.render_levels=2
    head,keys=add_head(rig);eyes=add_eyes(rig);add_hair(rig);brows=add_brows(rig);oral=add_oral(rig)
    speech=Speech();d=speech.seconds+.10
    def state(t):
        emo,_=speech_act(t,d);gaze,nuance,blink=performance('speech',t,d,speech.blink_centers())
        shape,seal,teeth,tongue,phone,vis=speech.frame(t-.06)
        set_expression(keys,eyes,shape,seal,emo,gaze,nuance,blink,brows,oral,tongue)
        q=K.make_pose(head_yaw=.09*math.sin(2.4*t),head_pitch=.025*math.sin(t*3))
        pose_rig(rig,*q[:2])
        u=min(1,max(0,t/d));u=u*u*(3-2*u)
        camera(cam,(.48-.12*u,-1.95+.07*u,1.71),(0,-.04,1.61),78)
        cam.data.dof.focus_distance=(cam.location-Vector((0,-.105,1.65))).length
        bpy.context.view_layer.update()
    if args.mode=='still':
        state(args.time);scene.render.filepath=str(out/'portrait.png');bpy.ops.render.render(write_still=True)
    else:
        import wave
        frame_count=math.ceil(d*args.fps);trace=[];scene.render.fps=args.fps
        for i in range(frame_count):
            t=i/args.fps;state(t);scene.render.filepath=str(out/f'{i:05d}.png');bpy.ops.render.render(write_still=True)
            trace.append({'frame':i,'t':t,'jaw':keys['jaw'].value,'blink':keys['blinkL'].value})
        pcm=np.zeros(round(frame_count/args.fps*speech.rate),dtype=np.int16);start=round(.06*speech.rate);pcm[start:start+speech.samples]=speech.pcm
        with wave.open(str(out/'audio.wav'),'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(speech.rate);f.writeframes(pcm.tobytes())
        (out/'trace.json').write_text(json.dumps(trace,indent=2))
        (out/'meta.json').write_text(json.dumps({'frames':frame_count,'fps':args.fps,'dimensions':[args.width,args.height],'source_samples':speech.samples,'source_bit_exact':bool(np.array_equal(pcm[start:start+speech.samples],speech.pcm)),'mesh_vertices':len(VERT),'shapes':len(keys),'quality_method':scene['quality_method']},indent=2))
if __name__=='__main__':main()
