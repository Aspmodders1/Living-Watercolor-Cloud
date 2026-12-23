"""Original dressed two-character technical audition, actual 3D renders."""
import os,sys,json,math,argparse
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from audition import setup
from demo import scene_setup,hide,camera
from pose import pose_rig
import interaction as I
import embrace as E
import frontal_hug as F
from cloth_motion import drive
import kinematics as K
def characters(fitted_cloth=False):
    a=setup(0,True,fitted_cloth);b=setup(1,True,fitted_cloth)
    return (a,b)
def animate(pair,poses,t,duration,progress=0.,velocity=0.):
    for i,(data,pose) in enumerate(zip(pair,poses)):
        rig,_,_,_,assets=data;pose_rig(rig,*pose[:2])
        keys=assets['keys'];u=float(K.smooth(min(t/.6,(duration-t)/.6,1)))
        keys['smile'].value=.11+.33*u
        keys['squintL'].value=.08*u;keys['squintR'].value=.08*u
        blink=math.exp(-((t-(.62+i*.31))/.065)**2)
        keys['blinkL'].value=blink;keys['blinkR'].value=blink
        drive(assets.get('cloth_keys'),pose,progress,velocity)
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--action',choices=['handshake','hug','side_hug','embrace','frontal_hug'],default='handshake');p.add_argument('--mode',choices=['stills','clip'],default='stills');p.add_argument('--width',type=int,default=480);p.add_argument('--height',type=int,default=480);p.add_argument('--samples',type=int,default=8);p.add_argument('--fps',type=int,default=30);args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    scene,cam,table,chair,cup=scene_setup(args.width,args.height,args.samples,True,True);hide(table+chair+[cup],True);scene.view_settings.exposure=-.15
    pair=characters(args.action in ('embrace','frontal_hug'))
    duration=2.6 if args.action=='handshake' else (F.DURATION if args.action=='frontal_hug' else E.DURATION if args.action=='embrace' else 3.)
    fn={'handshake':I.handshake,'hug':I.hug,'side_hug':I.side_hug,'embrace':E.pose,'frontal_hug':F.pose}[args.action]
    if args.mode=='stills':
        tests=[('approach',.50),('contact',duration/2),('detail',duration/2),('release',duration-.50)]
        if args.action in ('embrace','frontal_hug'):tests+=[('raise',.90),('reach',1.30),('settle',1.65)]
        if args.action=='frontal_hug':tests+=[('back_A',duration/2),('back_B',duration/2)]
    else:tests=[(f'{i:05d}',i/args.fps) for i in range(math.ceil(duration*args.fps))]
    scene.render.fps=args.fps
    for name,t in tests:
        poses=fn(t)[0]
        progress=fn(t)[1] if args.action in ('embrace','frontal_hug') else 0.
        velocity=(fn(min(t+.02,duration))[1]-fn(max(t-.02,0))[1])/.04 if args.action in ('embrace','frontal_hug') else 0.
        animate(pair,poses,t,duration,progress,velocity)
        if args.action=='frontal_hug' and name=='back_A':camera(cam,(-2.0,-1.65,1.50),(0,0,1.20),60)
        elif args.action=='frontal_hug' and name in ('detail','back_B'):camera(cam,(2.0,-1.65,1.55),(0,0,1.20),60)
        elif args.action=='frontal_hug':
            x=.65+.32*float(K.smooth(t/duration)) if args.mode=='clip' else .8
            camera(cam,(x,-3.15,1.38),(0,0,1.03),48)
        elif name=='detail' and args.action=='handshake':camera(cam,(-.12,-1.28,1.32),(0,0,1.12),67)
        elif name=='detail' and args.action in ('side_hug','embrace'):camera(cam,(1.45,2.1,1.50),(0,0,1.18),52)
        elif args.action=='embrace' and args.mode=='clip':
            # A single unbroken rear three-quarter view makes both hands and
            # the contact/release visible; no cut hides a motion defect.
            az=.42+.10*float(K.smooth(t/duration));camera(cam,(3.25*math.sin(az),3.25*math.cos(az),1.50),(0,0,1.00),48)
        else:camera(cam,(.25,-3.25,1.28),(0,0,1.12),48)
        bpy.context.view_layer.update();scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
    (out/'meta.json').write_text(json.dumps({'action':args.action,'mode':args.mode,'frames':len(tests),'fps':args.fps,'resolution':[args.width,args.height]},indent=2))
if __name__=='__main__':main()
