"""Render the four-stage technical audition from wholly original 3D geometry.
blender -b -t 4 --python demo.py -- --out /tmp/v19 --mode still|sample|full
"""
import os,sys,argparse,math,json,time
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import kinematics as K
from rig_mesh import material,armature,clothes,material_set,pose_rig,sphere,mesh
from face_rig import make_face,make_hair,set_face
from speech import Speech
from art_v21 import make_hair_v21,textile,apply_secondary
from acting_v21 import reaction,speech_act
from art_v22 import sculpt_character,material_refinement,set_refinement
from acting_v22 import performance

def cube(name,loc,scale,mat,bevel=.02):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat)
    if bevel:
        mod=o.modifiers.new('Rounded craftsmanship','BEVEL');mod.width=bevel;mod.segments=3
        o.modifiers.new('Normals','WEIGHTED_NORMAL')
    return o
def plain_sphere(name,loc,scale,mat):
    return sphere(name,loc,scale,mat)
def scene_setup(width=480,height=720,samples=16,quality=False,art=False):
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=samples;scene.cycles.use_denoising=False;scene.cycles.max_bounces=4;scene.cycles.diffuse_bounces=2;scene.cycles.glossy_bounces=2
    scene['quality_method']='raw'
    if quality:
        # Prefer a geometry-aware denoiser when the Blender build provides it.
        # Debian CPU builds may omit OIDN; the outer editor then applies
        # spatial-only NLMeans, never temporal averaging over movement.
        try:
            scene.cycles.denoiser='OPENIMAGEDENOISE'
            scene.cycles.use_denoising=True
            scene.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL'
            scene.cycles.denoising_prefilter='ACCURATE'
            scene['quality_method']='cycles-oidn'
        except (TypeError,ValueError,AttributeError):
            scene.cycles.use_denoising=False
            scene['quality_method']='ffmpeg-nlmeans-required'
        scene.cycles.seed=31
        scene.cycles.use_animated_seed=False
        scene.cycles.use_adaptive_sampling=True
        scene.cycles.adaptive_threshold=.035
        scene.cycles.adaptive_min_samples=min(8,samples)
    scene.render.resolution_x=width;scene.render.resolution_y=height;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    scene.render.fps=30;scene.render.film_transparent=False
    scene.world.color=(.15,.15,.15)
    try:
        scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
    except TypeError:
        scene.view_settings.view_transform='Filmic'
    if hasattr(scene,'eevee'): scene.eevee.taa_render_samples=samples
    floor=material('paper clay ground',(.19,.14,.10),.94,.28);wall=material('ochre lime plaster',(.33,.205,.12),.96,.28);wood=material('dark teak',(.12,.057,.025),.85,.25)
    cube('ground',(0,0,-.07),((30,30,.14) if art else (16,16,.14)),floor,.015)
    cube('back plaster wall',((0,3.2,3.40) if art else (0,3.2,1.78)),((26,.25,7.) if art else (12,.25,3.8)),wall)
    cube('wall baseboard',(0,3.04,.12),((26,.09,.23) if art else (12,.09,.23)),wood,.01)
    # Soft wall relief and window, kept outside the animation path.
    for x in [-2.8,2.8]:
        cube('window frame',(x,3.01,1.90),(1.14,.15,1.47),wood)
        cube('window light',(x,2.91,1.90),(.94,.025,1.28),material('blue dusk pane',(.17,.32,.37),.75,0))
        cube('transom',(x,2.88,1.90),(.96,.04,.05),wood,.006)
        cube('muntin',(x,2.88,1.90),(.055,.04,1.30),wood,.006)
    # seat and table hidden from non-action shots via collection / objects.
    furniture=[]
    tablemat=material('table walnut',(.18,.086,.038),.80,.22)
    furniture.append(cube('table top',(-.30,-.36,.923),(.62,.52,.08),tablemat,.025))
    for x in [-.54,-.06]:
        for y in [-.54,-.18]:furniture.append(cube('table leg',(x,y,.447),(.062,.062,.90),tablemat,.014))
    chair=[]
    chair.append(cube('bench seat',(0,.27,.43),(.56,.50,.075),tablemat,.022))
    for x in [-.22,.22]:
        for y in [.07,.47]:chair.append(cube('bench leg',(x,y,.205),(.067,.067,.41),tablemat))
    # Real hollow cup with wall, rim, bottom and interior.
    glassmat=material('terracotta glazed cup',(.16,.32,.32),.34,.13)
    rv=[(.038,-.065),(.048,-.059),(.055,.05),(.056,.065),(.048,.065),(.046,.051),(.035,-.052),(.002,-.054)]
    vs=[];faces=[];n=64
    for r,z in rv:
        for j in range(n):
            a=2*math.pi*j/n;vs.append((r*math.cos(a),r*math.sin(a),z))
    for i in range(len(rv)-1):
        for j in range(n):faces.append((i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j))
    faces += [tuple(reversed(range(n))),tuple((len(rv)-1)*n+j for j in range(n))]
    cup=mesh('Hollow cup',vs,faces,[glassmat])
    # Warm soft key from front side, cool fill, warm back/rim.
    def light(name,loc,color,energy,size,target):
        data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.color=color;data.shape='DISK';data.size=size
        o=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
    light('warm window key',(-3.3,-4.0,5.1),((1,.86,.70) if art else (1,.78,.54)),(610 if art else 650),(4.5 if art else 4.),(0,0,1.05))
    light('cool fill',(3,-2.1,3.0),((.66,.80,1) if art else (.50,.71,1)),(230 if art else 190),(4. if art else 3.),(0,0,1.0))
    light('rear rim',(.2,2.0,4.0),((1,.74,.44) if art else (1,.54,.25)),(300 if art else 410),(3. if art else 2.3),(0,0,1.45))
    camd=bpy.data.cameras.new('Cinema');cam=bpy.data.objects.new('Cinema',camd);bpy.context.collection.objects.link(cam);scene.camera=cam
    return scene,cam,furniture,chair,cup
def character(name,variant=0,art=False,cinema=False):
    art=art or cinema
    before=set(bpy.data.objects);rig=armature(name+' skeleton');m=material_set(name,variant)
    if cinema:material_refinement(m)
    clothes(name,rig,m)
    face=make_face(name,rig,m,art=art,cinema=cinema)
    if art:
        cap,face['hair_secondary']=make_hair_v21(name,rig,m,variant)
        face['hair_cap']=cap
        face['cloth_secondary']=textile(name,rig,m)
    else:make_hair(name,rig,m,variant)
    objs=[o for o in bpy.data.objects if o not in before]
    if cinema:sculpt_character(name,face,objs)
    return rig,face,objs
def hide(items,flag):
    for ob in items:ob.hide_render=bool(flag)
def camera(cam,loc,target,lens=45):
    cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=lens
def run():
    p=argparse.ArgumentParser();p.add_argument('--out',default='/tmp/v19');p.add_argument('--mode',choices=['still','sample','full','audition','cloud','motion-qa'],default='sample');p.add_argument('--width',type=int,default=360);p.add_argument('--height',type=int,default=640);p.add_argument('--fps',type=int,default=30);p.add_argument('--samples',type=int,default=12);p.add_argument('--wav');p.add_argument('--alignment');p.add_argument('--plan',type=Path);p.add_argument('--quality',action='store_true');p.add_argument('--quality-seed',type=int,default=31);p.add_argument('--motion-action',choices=['walk','run','turn','sit','stand','cup','handshake','hug','face'],default='walk');p.add_argument('--motion-seconds',type=float,default=.4);p.add_argument('--art-v21',action='store_true');p.add_argument('--cinema-v22',action='store_true');p.add_argument('--still-action',choices=['face','walk','turn','cup','speech','hug'],default='face');p.add_argument('--still-time',type=float,default=.18)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    args.art_v21=args.art_v21 or args.cinema_v22
    scene,cam,table,chair,cup=scene_setup(args.width,args.height,args.samples,args.quality,args.art_v21);a,fa,aa=character('Anaya',0,args.art_v21,args.cinema_v22);b,fb,bb=character('Isha',1,args.art_v21,args.cinema_v22)
    if args.cinema_v22:set_refinement(scene)
    scene.cycles.seed=args.quality_seed
    scene.render.fps=args.fps
    (out/'quality-render.json').write_text(json.dumps({'method':str(scene['quality_method']),'samples':args.samples,'seed':scene.cycles.seed,'fps':args.fps,'art_v21':args.art_v21,'cinema_v22':args.cinema_v22},indent=2))
    extra=[]
    # Motion and reaction shot sequence. Character's identity and geometry
    # stay constant through every cut; no separate sticker faces.
    speech=Speech(args.wav,args.alignment)
    seq=[('walk',2.36),('run',1.54),('turn',2.),('sit',2.),('stand',2.),('cup',4.),('handshake',2.6),('hug',3.),('face',3.),('speech',speech.seconds+.20)]
    if args.mode=='audition':seq=[('walk',1.18),('run',.77),('turn',1.6),('sit',1.5),('cup',3.5),('handshake',1.6),('hug',1.8),('speech',speech.seconds+.15)]
    if args.mode=='cloud':seq=[('walk',.4),('cup',.7),('speech',speech.seconds+.10)]
    if args.mode=='motion-qa':
        if args.plan or not .25<=args.motion_seconds<=2:raise ValueError('Motion QA is a silent .25–2 s single-shot test')
        seq=[(args.motion_action,args.motion_seconds)]
    if args.plan:
        plan=json.loads(args.plan.read_text())
        allowed={'walk','run','turn','sit','stand','cup','handshake','hug','face','speech'}
        if args.mode=='sample':raise ValueError('Plan requires continuous rendering')
        seq=[]
        for shot in plan['shots']:
            action=shot['action'];d=float(shot['seconds'])
            if action not in allowed or not math.isfinite(d) or not .25<=d<=8:raise ValueError('Unsupported V19 shot/duration')
            if action=='speech' and d<speech.seconds+.08:raise ValueError('Speech shot must contain actual audio')
            transition_frames=shot.get('outgoing_transition_frames',0)
            if type(transition_frames) is not int or not 0<=transition_frames<=args.fps//2:
                raise ValueError('Invalid outgoing transition frame count')
            if transition_frames and (not seq or action=='speech' or seq[-1][0]=='speech' or transition_frames>=round(d*args.fps)):
                raise ValueError('Outgoing transition forbidden across speech or outside shot')
            extra.append(transition_frames)
            seq.append((action,d))
        if not seq or len(seq)>16 or sum(d for a,d in seq)>60 or sum(a=='speech' for a,d in seq)!=1:raise ValueError('One verified speech shot, maximum 60 seconds/16 shots')
    sampletimes={'walk':[0,.33,.7,1.15,1.8],'run':[.2,.5,1.0],'turn':[.0,.66,1.33,2.0],'sit':[0,1,2],'stand':[0,1,2],'cup':[0,.7,1.07,1.5,2.05,2.7,3.1,3.8],'handshake':[.2,1.0,1.5,2.5],'face':[0,.6,1.2,1.8,2.45],'hug':[0,.8,1.5,2.9],'speech':[.1,.45,.9,1.4,1.9]}
    def state(action,t,d):
        hide(aa,False);hide(bb,action not in ('handshake','hug'));hide(table,action!='cup');hide(chair,action not in ('sit','stand'));hide([cup],action!='cup')
        emotion='calm';shape=(0,0,0);gaze=(0,0);closure=None;teeth=0.;tongue=0.;blink=None;nuance=(0.,0.)
        if action in ('walk','run'):
            q=K.locomotion(t,action=='run');root=q[0]['pelvis'][0];campos=root+np.array([2.55,-3.6,1.5]);campos[2]=1.47;camera(cam,campos,root+np.array([0,-.11,.04]),47)
        elif action=='turn':
            q=K.turn(t,d);camera(cam,(2.3,-3.55,1.45),(0,0,1.00),48)
        elif action in ('sit','stand'):
            q=K.sit(t,d,stand=action=='stand');camera(cam,(2.35,-3.4,1.48),(0,0,.95),48)
        elif action=='cup':
            q0,q1,q2,prop,held,curl=K.cup(t,d);q=q0,q1,q2;cup.location=prop
            camera(cam,(-2.25,-3.37,1.87),(-.14,-.07,1.21),54);emotion='worried';gaze=(-.006,-.004)
        elif action=='handshake':
            qs,point,reach=K.handshake(t,d);q=qs[0];pose_rig(b,*qs[1][:2]);set_face(fb,(0.,0.,0.),'happy',t,gaze=(-.006,0))
            camera(cam,(.3,-4.35,1.45),(0,0,1.02),46);emotion='happy';gaze=(.007,0)
        elif action=='hug':
            qs,u=K.hug(t,d);q=qs[0];pose_rig(b,*qs[1][:2]);set_face(fb,(0.,0.,0.),'happy',t);camera(cam,(.38,-3.2,1.56),(0,0,1.18),52);emotion='happy'
        elif action=='speech':
            q=K.make_pose(head_yaw=.085*math.sin(2.4*t),head_pitch=.02*math.sin(t*3));emotion='worried';gaze=(-.005,.001);shape,closure,teeth,tongue,phone,viseme=speech.frame(t-.06);camera(cam,(.30,-2.76,1.78),(0,-.035,1.69),90)
        else:
            # Facial micro-expression demonstration without claiming a phoneme
            # is spoken in this silent synthetic geometry test.
            q=K.make_pose(head_yaw=.17*math.sin(2.1*t),head_pitch=-.04*math.sin(t*2.3))
            emotion=['calm','worried','surprised','happy','sad'][min(4,int(t/.6))]
            shape=(.16+.55*math.sin(t*9)**2,.38*math.sin(t*4)**2,.20*math.sin(t*6)**2)
            gaze=(.008*math.sin(t*1.8),.002*math.sin(t*2))
            camera(cam,(.35,-2.0,1.78),(0,-.035,1.735),92)
        if args.art_v21:
            if action=='face':
                emotion,shape,gaze=reaction(t,d)
            elif action=='speech':
                emotion,gaze=speech_act(t,d)
            apply_secondary(fa,action,t)
            if action in ('hug','handshake'):apply_secondary(fb,action,t)
            cam.data.dof.use_dof=action in ('face','speech')
            if cam.data.dof.use_dof:
                cam.data.dof.focus_distance=(cam.location-Vector((0,-.075,1.74))).length
                cam.data.dof.aperture_fstop=9.
        if args.cinema_v22 and action in ('face','speech'):
            gaze,nuance,blink=performance(action,t,d,speech.blink_centers() if action=='speech' else None)
            u=max(0.,min(1.,t/d));smooth=u*u*(3-2*u)
            if action=='face':camera(cam,(.27,-1.97+.055*smooth,1.70),(0,-.035,1.67),86)
            else:camera(cam,(.32-.09*smooth,-2.56+.08*smooth,1.73),(0,-.035,1.60),88)
            cam.data.dof.focus_distance=(cam.location-Vector((0,-.095,1.71))).length
            cam.data.dof.aperture_fstop=7.5
        pose_rig(a,*q[:2]);set_face(fa,shape,emotion,t,gaze,blink=blink,closure=closure,teeth=teeth,tongue=tongue,nuance=nuance)
        bpy.context.view_layer.update()
    if args.mode=='still':
        state(args.still_action,args.still_time,3.);scene.render.filepath=str(out/'face.png');bpy.ops.render.render(write_still=True);return
    frame=0;trace=[];audio_start=None
    for shot_index,(action,d) in enumerate(seq):
        count=extra[shot_index] if extra else 0
        if count:
            # Render the outgoing pose at the next real time sample, instead
            # of repeating the last frame or inventing optical-flow frames.
            aux=out/'transition-out';aux.mkdir(exist_ok=True)
            old_action,old_d=seq[shot_index-1]
            for j in range(count-1):
                old_t=old_d+j/args.fps
                state(old_action,old_t,old_d)
                scene.render.filepath=str(aux/f'{frame+j:05d}.png')
                bpy.ops.render.render(write_still=True)
        if action=='speech':audio_start=frame/args.fps+.06
        times=sampletimes[action] if args.mode=='sample' else [j/args.fps for j in range(round(d*args.fps))]
        for i,t in enumerate(times):
            state(action,t,d);scene.render.filepath=str(out/f'{frame:05d}.png');bpy.ops.render.render(write_still=True)
            trace.append({'frame':frame,'action':action,'t':round(t,5),'fps':args.fps if args.mode=='full' else None});frame+=1
    (out/'trace.json').write_text(json.dumps(trace,indent=2))
    if args.mode not in ('sample','motion-qa'):
        import wave
        length=round(frame/args.fps*speech.rate);pcm=np.zeros(length,dtype=np.int16)
        start=round(audio_start*speech.rate);n=min(speech.samples,length-start);pcm[start:start+n]=speech.pcm[:n]
        with wave.open(str(out/'audio.wav'),'wb') as wf:wf.setnchannels(1);wf.setsampwidth(2);wf.setframerate(speech.rate);wf.writeframes(pcm.tobytes())
        (out/'audio-timing.json').write_text(json.dumps({'speech_start_s':audio_start,'speech_samples':speech.samples,'sample_rate':speech.rate,'render_frames':frame,'fps':args.fps},indent=2))
    print('V19 complete',frame,flush=True)
if __name__=='__main__':run()

