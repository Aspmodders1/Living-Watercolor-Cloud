"""Render an original Band Kamra shot on the real V24.5 3D rig at native 30fps."""
import argparse,sys,os,math,json
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT.parent/x) for x in ('rig-v24','rig-v23','rig-v19','lip-sync')]
import kinematics as K
from audition import setup
from demo import scene_setup,camera,hide,cube,plain_sphere
from rig_mesh import material
from pose import pose_rig
from cloth_motion import drive
from interaction import handshake
from locomotion import walk
from visemes import Track
import portrait as P
from mathutils import Vector
FPS=30
def v(*p):return np.array(p,float)
def clamp(x):return float(np.clip(x,0,1))
def ease(x):return float(K.smooth(clamp(x)))
def make_cast(variant):
 before=set(bpy.data.objects);parts=setup(variant,True,True)
 return parts,set(bpy.data.objects)-before
def visible(cast,on):
 for o in cast[1]:
  # Maintain V24.5 intentionally hidden anatomically layered donor/tunic/cuff.
  if o.name.startswith(('V24 dressed continuous donor body','Original relaxed teal tunic','Woven sleeve cuff')):continue
  o.hide_render=not on
def light(name,loc,color,energy,size,target):
 d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.color=color;d.shape='DISK';d.size=size
 o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();return o
def make_room(scene,cam,table,chair,cup):
 hide(table+chair+[cup],True)
 for o in list(bpy.data.objects):
  if o.name.startswith(('window frame','window light','transom','muntin','back plaster wall','wall baseboard')):o.hide_render=True
 floor=material('Smoked old floorboards',(.095,.066,.052),.83,.22)
 wall=material('Indigo limewash',(.13,.18,.19),.91,.34)
 warmwall=material('Weathered ochre wall',(.25,.18,.105),.9,.30)
 rim=material('Door surround aged teak',(.095,.040,.018),.73,.28)
 door=material('Dark aged varnished oak',(.16,.065,.025),.72,.30)
 brass=material('Tarnished bronze',(.37,.24,.09),.43,.12)
 cream=material('Keepsake cream paper',(.48,.41,.28),.9,.17)
 shadow=material('Old photograph sepia silhouette',(.095,.065,.042),.95,.10)
 dark=material('Door gap shadow',(.013,.009,.007),.95,0.)
 for j in range(15):
  cube('Floor plank '+str(j),((j-7)*.28,0,-.017),(.276,8,.035),floor,.003)
 cube('Rear plaster',(0,1.94,2.05),(8,.21,4.10),wall)
 cube('Left plaster',(-3,0,2.05),(.18,8,4.10),warmwall)
 cube('Skirting',(0,1.775,.095),(8,.10,.19),rim,.007)
 x=.64;y=1.78
 cube('Door darkness',(x,y,1.13),(1.23,.055,2.25),dark,.007)
 cube('Closed door',(x,y-.06,1.12),(1.08,.086,2.18),door,.012)
 for dx in (-.58,.58):cube('Tall architrave',(x+dx,y-.14,1.15),(.105,.15,2.32),rim,.013)
 cube('Door lintel',(x,y-.14,2.29),(1.26,.15,.115),rim,.012)
 for z,h in [(.53,.70),(1.53,.79)]:
  cube('Raised door panel',(x,y-.115,z),(.76,.044,h),rim,.02)
  cube('Inner door panel',(x,y-.145,z),(.66,.037,h-.10),door,.014)
 cube('Lock plate',(x+.40,y-.17,1.05),(.09,.025,.22),brass,.015)
 plain_sphere('Bronze handle',(x+.40,y-.232,1.10),(.063,.055,.063),brass)
 cube('Keyhole',(x+.40,y-.19,.987),(.021,.016,.036),dark,.006)
 # A distinct carved window, console and sepia keepsake in the room.
 cube('Window reveal',(-1.50,1.79,1.73),(1.21,.14,1.43),rim,.015)
 pane=material('Moonlit glass',(.065,.21,.30),.29,.03)
 cube('Night window',(-1.50,1.70,1.73),(1.05,.035,1.27),pane,.01)
 for xx in [-1.5]:cube('Window mullion',(xx,1.66,1.73),(.06,.055,1.31),rim,.005)
 cube('Window transom',(-1.5,1.66,1.73),(1.1,.05,.06),rim,.005)
 cube('Deep sill',(-1.50,1.61,1.02),(1.32,.34,.09),rim,.014)
 cube('Console top',(-1.49,1.25,.83),(1.01,.52,.08),rim,.02)
 for xx in [-1.91,-1.07]:
  for yy in [1.09,1.42]:cube('Console leg',(xx,yy,.41),(.075,.075,.80),rim,.012)
 # Original sculpted keepsake silhouette inside physical photo frame, not a pasted face.
 cube('Keepsake wood frame',(-1.60,1.40,1.045),(.34,.08,.43),rim,.012)
 cube('Keepsake paper',(-1.60,1.35,1.045),(.30,.015,.38),cream,.006)
 plain_sphere('Keepsake portrait head',(-1.60,1.335,1.115),(.060,.009,.078),shadow)
 plain_sphere('Keepsake portrait shoulders',(-1.60,1.335,.997),(.105,.009,.073),shadow)
 cube('Keepsake little brass accent',(-1.60,1.326,.892),(.12,.012,.013),brass,.003)
 # A lamp, with real practical illumination.
 plain_sphere('Lamp base',(-1.20,1.23,.88),(.12,.11,.03),brass)
 cube('Lamp stem',(-1.20,1.23,1.025),(.035,.035,.29),brass,.008)
 shade=material('Ivory lamp shade',(.61,.42,.19),.86,.20)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.19,radius2=.11,depth=.23,location=(-1.20,1.23,1.23))
 bpy.context.object.name='Warm lampshade';bpy.context.object.data.materials.append(shade)
 for o in bpy.data.objects:
  if o.type=='LIGHT':o.data.energy*=.47
 light('Moonlight window',(-1.55,1.38,2.27),(.36,.63,1),180,1.1,(0,-.4,1.3))
 light('Lamp warm pool',(-1.20,.96,1.26),(1,.59,.28),60,.55,(-.6,.3,1.20))
 light('Door cool rim',(1.5,.85,2.6),(.42,.69,1),120,1.8,(.2,-.3,1.30))
 scene.view_settings.exposure=.19
 scene.world.color=(.10,.10,.10)
 cam.data.dof.use_dof=True;cam.data.dof.aperture_fstop=4.2
def cam_at(cam,start,end,target,lens,u,focus=None):
 pos=K.lerp(v(*start),v(*end),ease(u))
 camera(cam,pos,target,lens)
 cam.data.dof.focus_distance=float(np.linalg.norm(pos-v(*(focus or target))))
def acting(cast,root,yaw,t,emo,gesture='still',head=0.,pitch=0.,speech=None,local=0.):
 rig,_,_,_,a=cast[0];r=v(*root);R=K.rz(yaw)
 hand={}
 phase=math.sin(t*2.15)
 breath=.004*math.sin(t*1.75)
 g=ease(t/.42)*( .80+.20*math.sin(t*1.65))
 if gesture=='plead':
  hand['R']=r+R@v(-.27,-.18-.10*g,.88+.30*g)
  hand['L']=r+R@v(.29,-.16,.88+.23*g)
 if gesture=='warn':
  hand['R']=r+R@v(-.28,-.18-.09*g,.91+.37*g)
 if gesture=='heart':
  hand['R']=r+R@v(-.12,-.21,1.08+.14*g)
 if gesture=='reach':
  hand['L']=r+R@v(.27,-.17-.23*g,.98+.22*g)
 p=K.make_pose(r,yaw,K.HIP_Z+breath,hands=hand,lean=.012*phase,twist=.017*math.sin(t*1.2),head_yaw=head+.035*math.sin(t*1.8),head_pitch=pitch+.012*math.cos(t*2),curls={'L':.14+.09*g,'R':.16+.10*g})
 pose_rig(rig,*p[:2]);drive(a['cloth_keys'],p,.3*phase,.18*math.cos(t*2.15))
 shape=(.02,.02,.04);seal=.18;tongue=0.
 if speech is not None:
  _,_,s=speech.sample(round(max(0,local)*24000))
  w,op,rd,teeth,tongue,seal=s
  shape=(float(np.clip(op/8,0,1)),float(rd),float(np.clip((w-8)/3,0,1)))
 blink=math.exp(-((t-(.72+2.4*round((t-.72)/2.4)))/.068)**2)
 P.set_expression(a['keys'],a['eyes'],shape,seal,emo,(.007*math.sin(t*.6),.003*math.cos(t*.8)),(.10*phase,.56*emo[-1]),blink,a['brows'],a['oral'],tongue)
 return p
def contact(casts,t,u):
 # Reuse calibrated V24.3 palm grasp; held at its verified interaction beat.
 phase=min(.98, .03+1.07*ease(u/.82));time=min(1.0,phase)*1.30
 poses,_,progress=handshake(time)
 for i,(c,p) in enumerate(zip(casts,poses)):
  rig,_,_,_,a=c[0];pose_rig(rig,*p[:2]);drive(a['cloth_keys'],p,progress,.0)
  P.set_expression(a['keys'],a['eyes'],(.02,0,.03),.1,(.02,.49,.43,.01,.75),(.002,0),(.1,.5),math.exp(-((t-.7-i*.45)/.07)**2),a['brows'],a['oral'],0.)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--manifest',required=True);ap.add_argument('--shot',type=int,required=True);ap.add_argument('--out',required=True);ap.add_argument('--width',type=int,default=540);ap.add_argument('--height',type=int,default=960);ap.add_argument('--samples',type=int,default=6);ap.add_argument('--stills',action='store_true');ap.add_argument('--engine',choices=['cycles','eevee'],default='cycles');ap.add_argument('--threads',type=int,default=4)
 a=ap.parse_args(sys.argv[sys.argv.index('--')+1:]);m=json.loads(Path(a.manifest).read_text());s=m['shots'][a.shot];c=m['cues'][s['cue']];kind=s['kind']
 out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 scene,cam,table,chair,cup=scene_setup(a.width,a.height,a.samples,True,True);make_room(scene,cam,table,chair,cup)
 scene.render.threads_mode='FIXED';scene.render.threads=a.threads
 if a.engine=='eevee':
  scene.render.engine='BLENDER_EEVEE_NEXT'
  scene.eevee.taa_render_samples=a.samples
 else:
  scene.cycles.samples=a.samples;scene.cycles.adaptive_min_samples=min(4,a.samples);scene.cycles.max_bounces=3
 # Sample verified speaking clips only. Mother second warning uses listener coverage.
 track=Track(c['segments'],c['samples']) if c['alignment_mode']=='script-constrained-acoustic-ctc' and not c['review_required'] else None
 casts=[make_cast(0),make_cast(1)];tara,mother=casts
 afraid=(.02,.35,.6,.02,.86);sad=(.02,.63,.25,.02,.24);warm=(.32,.23,.23,.04,.20);stern=(.01,.30,.52,.02,.70);shocked=(.0,.26,.83,.0,.98)
 for f in ([0,s['frames']//2,s['frames']-1] if a.stills else range(s['frames'])):
  t=f/FPS;u=f/max(s['frames']-1,1);globalt=(s['start_frame']+f-c['start_frame'])/FPS
  visible(tara,True);visible(mother,False)
  if kind=='hook':
   acting(tara,(-.10,.15,0),-.08,t,shocked,'plead',-.09,.01,track,globalt)
   cam_at(cam,(-.18,-2.0,1.65),(-.12,-1.66,1.68),(-.10,.12,1.54),61,u)
  elif kind=='memory':
   acting(tara,(-.98,.56,0),-1.15,t,sad,'heart',-.18,.10)
   cam_at(cam,(-2.05,-1.45,1.55),(-1.88,-1.23,1.57),(-1.0,.61,1.30),53,u)
  elif kind=='photo':
   visible(tara,False);cam_at(cam,(-1.87,.18,1.19),(-1.55,.36,1.16),(-1.60,1.33,1.055),61,u)
  elif kind=='lonely':
   acting(tara,(-.88,.28,0),-.76,t,sad,'heart',-.37,.14)
   cam_at(cam,(-2.05,-1.46,1.47),(-1.99,-1.25,1.49),(-.88,.28,1.50),65,u)
  elif kind=='mother':
   visible(tara,False);visible(mother,True)
   acting(mother,(.20,.40,0),.13,t,stern,'warn',.05,.045,track,globalt)
   cam_at(cam,(.47,-1.80,1.60),(.41,-1.57,1.62),(.20,.40,1.48),61,u)
  elif kind=='door':
   visible(tara,False);cam_at(cam,(-.15,-1.35,1.45),(.29,-.75,1.44),(.64,1.60,1.19),48,u)
  elif kind=='listen':
   acting(tara,(-.20,.47,0),2.25,t,afraid,'heart',-.10,-.035)
   cam_at(cam,(1.80,1.18,1.64),(1.62,1.13,1.62),(-.20,.47,1.50),62,u)
  elif kind in ('latch','doorvoice'):
   visible(tara,False)
   target=(1.04,1.55,1.09) if kind=='latch' else (.64,1.55,1.24)
   cam_at(cam,(1.42,-.03,1.35),(1.28,.22,1.24),target,70 if kind=='latch' else 54,u)
  elif kind=='relief':
   acting(tara,(-.22,.27,0),.20,t,warm,'heart',.19,-.04)
   cam_at(cam,(.27,-1.66,1.61),(.22,-1.44,1.61),(-.22,.27,1.53),65,u)
  elif kind=='approach':
   # Actual planted gait transformed into the door direction, not interpolated images.
   rig,_,_,_,aa=tara[0];p,o,st=walk(t*.66);R=K.rz(math.pi)
   root=v(.12,-.45,0);p={name:(R@x+root,R@y+root) for name,(x,y) in p.items()};o={name:R@x for name,x in o.items()}
   pose_rig(rig,p,o);drive(aa['cloth_keys'],(p,o,st),.35*math.sin(t*2),.10)
   y=p['pelvis'][0][1];cam_at(cam,(-1.84,-1.47,1.45),(-1.60,-.68,1.53),(.12,y,1.02),47,u)
  elif kind=='grasp':
   visible(mother,True);contact(casts,t,u)
   cam_at(cam,(-.06,-1.90,1.51),(.08,-1.55,1.45),(0,0,1.25),53,u)
  elif kind=='warning':
   visible(mother,True)
   acting(tara,(-.48,.02,0),1.18,t,afraid,'heart',.28,.0)
   acting(mother,(.47,.31,0),-1.2,t,stern,'warn',-.21,.04)
   # Camera on the listener, mother's non-approved mouth out of shot.
   cam_at(cam,(1.02,-1.65,1.65),(.92,-1.5,1.63),(-.48,.02,1.54),66,u)
   visible(mother,False)
  elif kind=='reaction':
   acting(tara,(-.18,.46,0),.62,t,afraid,'heart',.63,-.01)
   cam_at(cam,(.74,-1.35,1.68),(.63,-1.17,1.66),(-.18,.46,1.56),65,u)
  elif kind=='behind':
   visible(mother,True)
   acting(tara,(-.32,.10,0),2.72,t,afraid,'heart',-.12,-.02)
   acting(mother,(.40,-.30,0),2.91,t,stern,'still',.02,.025)
   cam_at(cam,(-1.56,-1.79,1.76),(-1.24,-1.55,1.67),(.05,.38,1.38),47,u)
  else:
   visible(mother,True)
   acting(tara,(-.30,.12,0),.14,t,shocked,'heart',-.22+.34*ease(u),.02)
   acting(mother,(.49,.72,0),-.20,t,(.04,.0,.22,.0,.46),'still',-.07,.01)
   cam_at(cam,(.07,-2.44,1.66),(.02,-2.19,1.66),(.06,.38,1.49),54,u)
  bpy.context.view_layer.update()
  scene.render.filepath=str(out/f'{f:05d}.png');bpy.ops.render.render(write_still=True)
 print('RENDERED',kind,s['frames'], 'native frames' if not a.stills else 'sampled stills')
if __name__=='__main__':main()
