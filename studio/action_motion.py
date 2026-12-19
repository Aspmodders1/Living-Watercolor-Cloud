"""Continuous action layers on V3's exact acoustic and grounded gait pipeline."""
import math
from motion import Director,ease,clamp,pulse,lerp
from catalog import AGES,BUILDS
from action_rig import geometry
ACTIONS={'sit','crouch','jump','wave','reach','pick','carry','place','hug','stand','turn'}
def envelope(t,a,b,r=.35):return pulse(t,a,b,min(r,(b-a)*.45))
def local_from_world(p,s,point):
    x,y,z=s['root'];g=geometry(p,s)
    yy=(point[1]-y)/z+360
    # Body transform is monotone in y; invert numerically to include breathing.
    lo,hi=-100.,400.
    for _ in range(28):
        py=(lo+hi)/2;u=clamp((224-py)/120)
        v=g['hip_y']+(py-224)*g['torso']+s['breath']*u
        if v<yy:lo=py
        else:hi=py
    py=(lo+hi)/2;u=clamp((224-py)/120)
    return ((point[0]-x)/(z*s['facing'])-(s['torso_lean']+(4 if p['age']=='elder' else 0))*u,py)
class ActionDirector(Director):
    def sample(self,cid,t,sample,mouth,viseme):
        s=super().sample(cid,t,sample,mouth,viseme);p=self.scene['profiles'][cid]
        s['pose_drop']=0.;s['arm_targets']={};s['air_height']=0.;s['action']='idle';s['action_weight']=0.
        for a in self.actors[cid].get('actions',[]):
            start,end=a['from'],a['to'];w=envelope(t,start,end)
            if w<=0:continue
            kind=a['kind'];s['action']=kind;s['action_weight']=w
            if kind in ('sit','crouch','stand'):
                drop={'sit':62,'crouch':47,'stand':0}[kind]*AGES[p['age']][5]
                s['pose_drop']=drop*w;s['torso_lean']+=(8 if kind=='sit' else 19)*w
                if kind=='sit':
                    s['arm_targets']={-1:(-47,206),1:(47,206)}
            elif kind=='jump':
                u=clamp((t-start)/(end-start))
                x,y,z=s['root']
                # Anticipation, airborne ballistic arc, cushioned landing.
                if u<.2:s['pose_drop']=33*ease(u/.2)
                elif u<.8:
                    q=(u-.2)/.6;lift=4*q*(1-q)*73*z
                    s['root']=(x,y-lift,z);s['air_height']=lift
                    s['pose_drop']=12*math.sin(math.pi*q)
                    for v in s['legs'].values():
                        tx,ty=v['target'];v['target']=(tx,ty-12*math.sin(math.pi*q));v['planted']=False
                        v['target_world']=(x+s['facing']*tx*z,y-lift+(v['target'][1]-360)*z)
                    s['gesture']=(42,-75)
                else:s['pose_drop']=33*(1-ease((u-.8)/.2))
            elif kind=='wave':
                s['gesture']=lerp(s['gesture'],(33+15*math.sin((t-start)*12),-101),w)
            elif kind=='turn':
                # Frontal rig: gaze/head/torso orientation shift, not a 3D back view.
                s['gaze']=(math.sin((t-start)/(end-start)*math.pi)*w,0)
                s['head_tilt']+=.13*w;s['torso_lean']+=9*w
            elif kind=='hug':
                other=a['target'];ox,oy,oz=self.gaits[other].root(t)[0]
                target=(ox+(s['root'][0]-ox)*.36,oy-208*oz)
                q=local_from_world(p,s,target)
                s['gesture']=lerp(s['gesture'],(q[0]-47,q[1]-213),w)
                s['arm_targets'][-1]=lerp((-47,213),(q[0]-12,q[1]+12),w)
                s['arm_targets'][1]=lerp((47,213),q,w)
                s['torso_lean']+=12*w
            elif kind in ('reach','pick','carry','place'):
                prop=self.scene['studio_prop'];point=prop['point']
                # Hand starts and finishes in resting hold; prop changes parent only at contact.
                q=local_from_world(p,s,point)
                hold=(-65,164);neutral=(-47,213)
                if kind=='pick':
                    u=clamp((t-start)/(end-start))
                    q=lerp(neutral,q,ease(u/.48)) if u<.48 else lerp(q,hold,ease((u-.48)/.52))
                elif kind=='place':
                    u=clamp((t-start)/(end-start))
                    q=lerp(hold,q,ease(u/.52)) if u<.52 else lerp(q,neutral,ease((u-.52)/.48))
                elif kind=='carry':q=hold
                else:q=lerp(neutral,q,w)
                s['arm_targets'][-1]=q
        return s

def prop_owned(sc,t):
    prop=sc.get('studio_prop')
    if not prop:return None
    return prop['owner'] if prop['pickup']<=t<prop['release'] else None
