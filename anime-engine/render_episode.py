"""Render a 60s original Hindi anime episode: true Blender 3D plates + articulated
planar Blender character meshes rasterized with antialiasing, exact voice clock.
"""
import bpy,sys,math,random,subprocess,json,argparse,time
from pathlib import Path
from mathutils import Vector
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageEnhance
sys.path.insert(0,str(Path(__file__).resolve().parent))
from art import compact_rig
from rig import build,pose,visible,place_segment
from motion import smooth,key,ik,angle
from episode_world import world
from episode_lip import Clock
P=argparse.ArgumentParser();P.add_argument('--lips',required=True);P.add_argument('--audio',required=True);P.add_argument('--out',required=True);P.add_argument('--width',type=int,default=540);P.add_argument('--fps',type=int,default=24);P.add_argument('--seconds',type=float,default=60);P.add_argument('--still',type=float);P.add_argument('--start',type=float,default=0);P.add_argument('--plates',default='/tmp/lantern-plates');args=P.parse_args(sys.argv[sys.argv.index('--')+1:])
W=args.width;H=round(W*16/9/2)*2;SS=1.5;RW=round(W*SS);RH=round(H*SS);FPS=args.fps
assert 160<=W<=1080 and W%2==0 and 8<=FPS<=30 and 0<=args.start<60 and 0<args.seconds<=60-args.start
plate_dir=Path(args.plates);plate_dir.mkdir(parents=True,exist_ok=True)
clock=Clock(json.loads(Path(args.lips).read_text()))
# Cut points align with the recorded characters and story beats.
SHOTS=[(0,3.7,0,'establish'),(3.7,9.92,0,'meera'),(9.92,12.65,1,'wide'),(12.65,16.62,1,'aarav'),(16.62,20,1,'meera'),(20,25.35,2,'wide'),(25.35,29.4,2,'aarav'),(29.4,32.55,3,'wide'),(32.55,36.60,3,'aarav'),(36.60,40,3,'meera'),(40,45.35,4,'meera'),(45.35,49.5,4,'wide'),(49.5,51.55,5,'establish'),(51.55,54.55,5,'aarav'),(54.55,58.6,5,'meera'),(58.6,60,5,'wide')]
fontpath='/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf'
from PIL import features
try: font=ImageFont.truetype(fontpath,max(16,round(W*.046)));titlefont=ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf',round(W*.077))
except OSError:font=ImageFont.load_default();titlefont=font
rng=random.Random(417);particles=[(rng.random(),rng.random(),rng.uniform(.6,1.3),rng.random()*6.28) for _ in range(65)]
def srgb(x):
    return int(round(255*(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)))
def cache(root):
    result=[]
    for o in root.children_recursive:
        if o.type!='MESH':continue
        verts=np.ones((len(o.data.vertices),4),np.float32)
        if len(verts)==0:continue
        verts[:,:3]=np.array([tuple(v.co) for v in o.data.vertices],np.float32)
        faces=[]
        for f in o.data.polygons:
            ids=list(f.vertices);c=tuple(max(0,min(255,srgb(k))) for k in o.data.materials[f.material_index].diffuse_color[:3]);faces.append((float(verts[ids,1].mean()),ids,c))
        result.append((o,verts,faces))
    return result
def set_cam(cam,kind,stage):
    if kind=='meera':x=-.86 if stage>0 else -.48;z=2.14;scale=2.75
    elif kind=='aarav':x=.93;z=2.14;scale=2.75
    elif kind=='establish':x=0;z=1.47;scale=6.25
    else:x=0;z=1.53;scale=6.45
    cam.location=(x+.035,-13,z+.70);cam.rotation_euler=(Vector((x,0,z))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
    bpy.context.view_layer.update()
def setup(stage):
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    for m in list(bpy.data.meshes):
        if not m.users:bpy.data.meshes.remove(m)
    sc=bpy.context.scene;sc.render.engine='BLENDER_WORKBENCH';s=sc.display.shading;s.light='FLAT';s.color_type='MATERIAL';s.show_shadows=True;s.show_cavity=False;s.show_object_outline=False;s.background_type='WORLD';sc.world.color=(.15,.20,.25);sc.view_settings.view_transform='Standard'
    world(stage);m=build('Mira');a=build('Ari');compact_rig(m['root']);compact_rig(a['root'])
    bpy.ops.object.camera_add();cam=bpy.context.object;sc.camera=cam;sc.render.resolution_x=W;sc.render.resolution_y=H;sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
    return sc,cam,m,a,cache(m['root']),cache(a['root'])
def plate(sc,cam,m,a,shot_index):
    # Real Blender background 3D render with the animated 2D layers hidden.
    dest=plate_dir/f'plate-{shot_index:02d}-{W}.png';visible(m['root'],False);visible(a['root'],False);sc.render.filepath=str(dest);bpy.ops.render.render(write_still=True);visible(m['root'],True);visible(a['root'],True)
    return Image.open(dest).convert('RGB').resize((RW,RH),Image.Resampling.BICUBIC)
def cast_pose(r,stage,t,actor,speaking,shape):
    st=t-stage*10
    # Scripted locomotion, anticipation, recovery and distinct actor eye lines.
    side=-1 if actor=='meera' else 1
    if stage==0:
        x=-1.18+.69*smooth(st/3.1);action='walk' if st<3.1 else 'kneel' if st<4.0 else 'hope';emotion='surprised' if st>3 else 'worried'
        u=min(1,st/3.1) if st<3.1 else min(1,(st-3.1)/.9) if st<4 else min(1,(st-4)/1.3)
        duration=3.1 if st<3.1 else 1.2
    elif stage==1:
        x=-.92 if actor=='meera' else 1.48-.57*smooth(st/2.4)
        action='comfort' if actor=='meera' and st>6.35 else 'wait' if actor=='meera' else 'run' if st<2.4 else 'sad'
        emotion='warm' if actor=='meera' else 'worried'
        u=min(1,st/2.4) if action=='run' else min(1,max(0,(st-6.35)/1.2)) if action=='comfort' else 1
        duration=2.4
    elif stage==2:
        x=(-1.05 if actor=='meera' else .77)+.32*smooth(st/9)
        action='walk';emotion='determined' if actor=='meera' else 'worried';u=min(1,st/9);duration=9
    elif stage==3:
        x=-.95 if actor=='meera' else .92
        action=('stumble' if st<1.65 else 'reach' if actor=='meera' and st>6.5 else 'sad' if actor=='aarav' else 'wait')
        emotion='surprised' if st<3.2 or actor=='meera' and st>6.25 else 'worried';u=st/1.65 if st<1.65 else min(1,(st-1.65)/2);duration=1.65
    elif stage==4:
        x=(-.92 if actor=='meera' else .90)+.20*smooth(st/9)
        action='reach' if actor=='meera' and st<4.9 else 'walk';emotion='happy';u=min(1,st/(4.9 if action=='reach' else 9.6));duration=4.9 if action=='reach' else 9.6
    else:
        x=-.93 if actor=='meera' else .72+.32*smooth(st/2.0)
        action='hope' if actor=='meera' or st>2 else 'run';emotion='happy';u=min(1,st/2);duration=2
    # Maintain the story positions across camera cuts. Foot targets still use the rig IK.
    pose(r,action,emotion,t,u,side,1,duration);r['root'].location.x=x
    r['root'].location.y=.015 if actor=='aarav' else 0
    # continuous soft breathing and speech nod, distinct pupil/eyebrow acting
    b=r['body'];r['head'].rotation_euler.y+=.018*math.sin(t*3.2+(0 if actor=='meera' else 1.4))
    if speaking:
        for mouth in r['mouths'].values():visible(mouth,False)
        r['head'].rotation_euler.y+=.014*math.sin(t*7.1)*min(1,shape[1]*20)
        for s in (-1,1):r['brow'+str(s)].location.z+=.006*math.sin(6*t)
    # Leading wrist carries the lantern after pickup, solve shoulder/elbow to grip.
    if actor=='meera' and (stage>0 or st>3.05):
        s=1;up,lo,hand,y=r['arm'+str(s)];shoulder=(s*.29,2.015)
        reach=smooth((st-3.05)/1.05) if stage==0 else 1
        target=(.29+.11*reach,1.42+.16*reach+.02*math.sin(t*5))
        k,w=ik(shoulder,target,.38,.35,-s);place_segment(up,shoulder,k,y);place_segment(lo,k,w,y-.008);hand.location=(w[0],y-.021,w[1]);hand.rotation_euler.y=0
    return x,action
def project_func(cam):
    inv=np.array(cam.matrix_world.inverted(),np.float32);scale=cam.data.ortho_scale;xx=RW/(scale*(RW/RH));yy=RH/scale
    def project(v):
        q=v@inv.T;return np.column_stack((RW*.5+q[:,0]*xx,RH*.5-q[:,1]*yy))
    return project,xx
def raster(draw,collections,project,stage):
    layers=[];projected=[]
    grade=[(1.0,.98,1.02),(.98,.97,1.04),(.84,.90,1.02),(.77,.86,1.03),(.88,1,1.04),(1.06,1.01,.91)][stage]
    for collection in collections:
        for obj,verts,faces in collection:
            if obj.hide_render:continue
            matrix=np.array(obj.matrix_world,np.float32);world_v=verts@matrix.T;xy=project(world_v)
            if xy[:,0].max()<0 or xy[:,0].min()>RW or xy[:,1].max()<0 or xy[:,1].min()>RH:continue
            idx=len(projected);projected.append(xy)
            depth=float(matrix[1,3])
            for local_y,ids,col in faces:layers.append((depth+local_y,idx,ids,col))
    layers.sort(key=lambda x:-x[0])
    for _,idx,ids,col in layers:
        arr=projected[idx][ids];pts=[tuple(v) for v in arr.tolist()]
        c=tuple(min(255,int(x*k)) for x,k in zip(col,grade));draw.polygon(pts,fill=c)
def projpt(project,point):return tuple(project(np.array([[*point,1]],np.float32))[0])
def mouth(draw,r,project,shape):
    w,op,teeth,tongue=shape;matrix=np.array(r['head'].matrix_world,np.float32)
    def contour(points,col):
        pts=np.array([(x,-.086,-.167+z,1) for x,z in points],np.float32)@matrix.T;draw.polygon([tuple(v) for v in project(pts)],fill=col)
    if op<.008:
        contour([(-w,.005),(0,.009),(w,.005),(w,-.005),(0,-.009),(-w,-.005)],(48,36,45));return
    contour([(w*math.cos(i*math.pi/16),op*math.sin(i*math.pi/16)) for i in range(32)],(54,36,44))
    if teeth>.25:
        contour([(-w*.70,op*.48),(-w*.45,op*.70),(w*.45,op*.70),(w*.70,op*.48),(w*.60,op*.22),(-w*.60,op*.22)],(247,226,208))
    if tongue>.25 and op>.023:
        contour([(w*.48*math.cos(i*math.pi/12),-op*.48+op*.23*math.sin(i*math.pi/12)) for i in range(24)],(189,99,111))
def lantern(img,project,px,scale,lit):
    x,y=projpt(project,px);u=scale*.15;d=ImageDraw.Draw(img)
    if not(-u*5<x<RW+u*5 and -u*5<y<RH+u*5):return
    if lit>0:
        radius=round(u*5.7);glow=Image.new('RGBA',(radius*2,radius*2));gd=ImageDraw.Draw(glow,'RGBA')
        for k in range(12,0,-1):
            r=radius*k/12;alpha=int(lit*(14+3*(12-k)));gd.ellipse((radius-r,radius-r,radius+r,radius+r),fill=(255,175,77,alpha))
        img.paste(glow,(round(x-radius),round(y-radius)),glow)
        d=ImageDraw.Draw(img)
    d.arc((x-u*.63,y-u*1.68,x+u*.63,y-u*.26),180,360,fill=(49,43,50),width=max(2,round(u*.14)))
    d.rounded_rectangle((x-u*.65,y-u*.63,x+u*.65,y+u*.75),radius=max(1,round(u*.13)),fill=(45,52,61),outline=(24,30,44),width=max(1,round(u*.09)))
    gc=(int(86+158*lit),int(92+89*lit),int(102-37*lit));d.rounded_rectangle((x-u*.46,y-u*.46,x+u*.46,y+u*.47),radius=max(1,round(u*.09)),fill=gc)
    d.line((x-u*.54,y-u*.65,x-u*.54,y+u*.68),fill=(140,121,96),width=max(1,round(u*.12)))
    d.line((x+u*.54,y-u*.65,x+u*.54,y+u*.68),fill=(140,121,96),width=max(1,round(u*.12)))
    if lit>.1:d.ellipse((x-u*.11,y-u*.22,x+u*.11,y+u*.30),fill=(255,241,174))
    d.polygon([(x-u*.79,y-u*.55),(x,y-u*.85),(x+u*.79,y-u*.55)],fill=(70,63,61));d.rectangle((x-u*.78,y+u*.65,x+u*.78,y+u*.85),fill=(51,49,54))
def atmosphere(img,t,stage):
    d=ImageDraw.Draw(img,'RGBA')
    if stage in (2,3):
        for xx,yy,s,q in particles:
            x=((xx+t*.092*s)%1)*RW;y=((yy+t*.67*s)%1)*RH;d.line((x,y,x-8*s,y+20*s),fill=(177,211,220,95),width=max(1,round(SS)))
    if stage>=4:
        for xx,yy,s,q in particles[:36]:
            x=(xx+.04*math.sin(t*.37+q))*RW;y=(.15+yy*.62+.026*math.cos(t*.8+q))*RH;alpha=int(90+155*(.5+.5*math.sin(t*2.4+q)));r=2.4*s*SS
            d.ellipse((x-r*3,y-r*3,x+r*3,y+r*3),fill=(248,205,95,max(1,alpha//7)));d.ellipse((x-r,y-r,x+r,y+r),fill=(255,235,144,alpha))
def textoverlay(im,t,dialogue):
    d=ImageDraw.Draw(im,'RGBA')
    if t<2.1:
        label='खोई हुई लालटेन';b=d.textbbox((0,0),label,font=titlefont);tw=b[2]-b[0];x=(W-tw)/2;d.rounded_rectangle((x-14,H*.08-9,x+tw+14,H*.08+round(W*.1)),radius=10,fill=(17,26,37,185));d.text((x,H*.08-4),label,font=titlefont,fill=(255,225,173,255))
    if dialogue:
        words=dialogue.split();lines=[];row=''
        for word in words:
            trial=(row+' '+word).strip()
            if row and d.textlength(trial,font=font)>W*.84:lines.append(row);row=word
            else:row=trial
        if row:lines.append(row)
        line_h=round(W*.062);y=H-round(H*.09)-line_h*len(lines);d.rounded_rectangle((W*.045,y-9,W*.955,y+line_h*len(lines)+8),radius=9,fill=(12,19,30,203))
        for i,line in enumerate(lines):
            tw=d.textlength(line,font=font);d.text(((W-tw)/2,y+i*line_h),line,font=font,fill=(255,245,225,255))
# Precomputed low-resolution vignette, larger foreground glow via alpha compositing.
yy,xx=np.ogrid[-1:1:complex(0,RH),-1:1:complex(0,RW)];v=np.clip((xx*xx+yy*yy-.45)*.17,0,.29);vignette=Image.fromarray(np.uint8(v*255),'L')
def finish(im,t,dialogue,shotstart,shotend):
    dark=Image.new('RGB',im.size,(15,22,35));im=Image.composite(dark,im,vignette)
    # Gentle analog camera push; bounded image crop, no frame interpolation.
    zoom=1+.033*smooth((t-shotstart)/max(.01,shotend-shotstart));cw=round(RW/zoom);ch=round(RH/zoom);im=im.crop(((RW-cw)//2,(RH-ch)//2,(RW+cw)//2,(RH+ch)//2)).resize((W,H),Image.Resampling.LANCZOS);textoverlay(im,t,dialogue);return im
def render():
    out=Path(args.out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
    if args.still is None:
        process=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-ss',str(args.start),'-i',args.audio,'-t',str(args.seconds),'-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
    frames=1 if args.still is not None else round(args.seconds*FPS);laststage=-1;lastshot=-1;started=time.time()
    for f in range(frames):
        t=args.still if args.still is not None else args.start+(f+.5)/FPS
        shot_idx=next(i for i,s in enumerate(SHOTS) if s[0]<=t<s[1]);start,end,stage,kind=SHOTS[shot_idx]
        if stage!=laststage:sc,cam,m,a,mc,ac=setup(stage);laststage=stage
        if shot_idx!=lastshot:
            set_cam(cam,kind,stage);bg=plate(sc,cam,m,a,shot_idx);project,scale=project_func(cam);lastshot=shot_idx
        speaker,lips,dialogue,viseme=clock.at(t);cast_pose(m,stage,t,'meera',speaker=='meera',lips or (0,0,0,0));cast_pose(a,stage,t,'aarav',speaker=='aarav',lips or (0,0,0,0));bpy.context.view_layer.update()
        im=bg.copy();d=ImageDraw.Draw(im)
        # Contact ellipse is projected onto the 3D ground rather than floating below the actor.
        for r in ([m] if stage==0 else [m,a]):
            x,y=projpt(project,(r['root'].location.x,0,.02));d.ellipse((x-scale*.39,y-scale*.065,x+scale*.39,y+scale*.065),fill=(39,45,58))
        raster(d,[mc] if stage==0 else [mc,ac],project,stage)
        if speaker=='meera':mouth(d,m,project,lips)
        elif speaker=='aarav' and stage!=0:mouth(d,a,project,lips)
        if stage==0 and t<3.05:lamp=(.04,-.28,.18)
        else:
            loc=m['arm1'][2].matrix_world.translation;grip=(loc.x,-.30,loc.z-.29)
            if stage==0 and t<4.2:
                q=smooth((t-3.05)/1.15);lamp=(.04+(grip[0]-.04)*q,-.30,.18+(grip[2]-.18)*q)
            else:lamp=grip
        lit=(1.0 if t<28.5 else 1-smooth((t-28.5)/2.8)) if t<31.3 else 0
        lit*=.89+.11*math.sin(t*8.22)
        lantern(im,project,lamp,scale,lit);atmosphere(im,t,stage)
        im=finish(im,t,dialogue,start,end)
        if args.still is not None:im.save(out);break
        process.stdin.write(im.tobytes())
        if (f+1)%120==0:print(f'FRAMES {f+1}/{frames} ELAPSED {time.time()-started:.1f}s',flush=True)
    if args.still is None:
        process.stdin.close();rc=process.wait()
        if rc:raise RuntimeError('FFmpeg failed: '+str(rc))
    print('EPISODE_RENDER_COMPLETE',frames,flush=True)
render()
