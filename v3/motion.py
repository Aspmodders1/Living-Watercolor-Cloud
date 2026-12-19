"""Deterministic performance director and 2D IK; all time is continuous seconds."""
import math, bisect, random
import numpy as np
from dataclasses import dataclass
TAU=math.tau
def clamp(x,a=0.,b=1.):return max(a,min(b,x))
def ease(x):x=clamp(x);return x*x*x*(10+x*(-15+6*x))
def mix(a,b,u):return (1-u)*a+u*b
def lerp(a,b,u):return tuple(mix(x,y,u) for x,y in zip(a,b))
def pulse(t,a,b,r=.3):
    return ease((t-a)/r)*ease((b-t)/r) if a<t<b else 0.
def rotate(p,center,ang):
    x,y=p[0]-center[0],p[1]-center[1];c,s=math.cos(ang),math.sin(ang)
    return center[0]+x*c-y*s,center[1]+x*s+y*c
def ik(origin,target,l1,l2,bend=1):
    """Two fixed-length links, with a reach clamp. Returns knee and reachable end."""
    dx,dy=target[0]-origin[0],target[1]-origin[1];r=math.hypot(dx,dy)
    ux,uy=(dx/r,dy/r) if r>1e-8 else (0.,1.)
    d=clamp(r,abs(l1-l2)+.001,l1+l2-.001)
    h=(l1*l1-l2*l2+d*d)/(2*d);k=math.sqrt(max(0.,l1*l1-h*h))
    return (origin[0]+h*ux-bend*k*uy,origin[1]+h*uy+bend*k*ux),(origin[0]+d*ux,origin[1]+d*uy)

class Gait:
    """Alternating swing steps, anchored world-space stance contacts.
    Paths use destination progress (not a free-running sine), hence no treadmill sliding."""
    def __init__(self,actor,duration):
        self.a=actor;self.end=duration*actor.get('arrive',1);self.facing=actor.get('facing',1)
        self.moving=actor['motion']!='idle' and math.dist(actor['from'][:2],actor['to'][:2])>1
        d=math.dist(actor['from'][:2],actor['to'][:2])/max(.35,(actor['from'][2]+actor['to'][2])/2)
        self.n=max(2,math.ceil(d/(45 if actor['motion']=='run' else 30)),math.ceil(abs(actor['to'][1]-actor['from'][1])/20)) if self.moving else 0
        # An even number lands both feet exactly at the authored endpoint.
        if self.n%2:self.n+=1
        self.events={-1:[],1:[]}
        for j in range(self.n):
            side=-1 if j%2==0 else 1
            # penultimate foot also reaches finish, so final stance never snaps.
            u=min(1.,(j+2)/self.n)
            self.events[side].append((j/self.n,(j+1)/self.n,self.contact(side,u)))
    def root(self,t):
        u=ease(t/max(.001,self.end)) if self.moving else 0.
        return lerp(self.a['from'],self.a['to'],u),u
    def contact(self,side,u):
        x,y,z=lerp(self.a['from'],self.a['to'],u)
        return (x+self.facing*side*20*z,y-12*z)
    def foot(self,side,u,z):
        current=self.contact(side,0)
        for start,end,target in self.events[side]:
            if u<start:break
            if u<end:
                f=clamp((u-start)/(end-start));q=lerp(current,target,ease(f))
                lift=(21 if self.a['motion']=='run' else 12)*z*math.sin(math.pi*f)**2
                return (q[0],q[1]-lift),False
            current=target
        return current,True
    def sample(self,t):
        (x,y,z),u=self.root(t)
        speed=30*(clamp(t/self.end)**2)*(1-clamp(t/self.end))**2/1.875 if self.moving and t<self.end else 0.
        phase=u*self.n; swing=math.sin(math.pi*phase)*speed
        bob=(2.5+3*abs(swing))*speed
        # Lower pelvis during walk, with leg reach reserved for stance steps.
        pelvis=4.5*speed-bob*.45
        legs={}
        targets={}
        for side in (-1,1):
            world,plant=self.foot(side,u,z)
            ankle=((world[0]-x)/(z*self.facing),(world[1]-y)/z+360)
            targets[side]=(world,plant,ankle)
            dx=ankle[0]-side*19
            # Keep the supporting leg within reach during depth/scale changes.
            pelvis=max(pelvis,ankle[1]-224-math.sqrt(max(4.,124.5**2-dx**2)))
        for side,(world,plant,ankle) in targets.items():
            hip=(side*19,224+pelvis)
            knee,reach=ik(hip,ankle,64,61,-side)
            legs[side]={'hip':hip,'knee':knee,'ankle':reach,'target':ankle,'planted':plant,
                        'world':(x+self.facing*reach[0]*z,y+(reach[1]-360)*z),'target_world':world,
                        'reach_error':math.dist(ankle,reach)*z}
        return {'root':(x,y,z),'progress':u,'speed':speed,'phase':phase,'swing':swing,'pelvis':pelvis,'legs':legs}

# Eye opening, brows inner rise, smile, worry, focus, tears, head tilt, torso posture.
EMOTIONS={'calm':(4.8,0,0,0,0,0,0,0), 'curious':(6.8,1.9,.15,0,.15,0,-5,-1),
 'kind':(4.7,1,1,.05,0,0,4,0), 'worried':(6.0,2.9,0,.85,0,0,-5,3),
 'focused':(3.5,-.7,0,.25,.95,0,-2,4), 'sad':(3.2,3.3,0,1,0,.65,7,5),
 'happy':(3.8,.3,1,0,0,0,-3,-2),'cry':(2.9,3.4,0,1,0,1,9,5),
 'wonder':(7.1,2.5,.2,0,0,0,-6,-2),'anger':(2.7,-2,0,.30,1,0,-7,6)}
GESTURES={'rest':(0,0),'question':(19,-43),'reassure':(44,-25),'point':(70,-73),
 'chest':(-28,-55),'shield':(39,-59),'grief':(-29,-46),'celebrate':(40,-82),'reach':(70,-35)}
class Director:
    def __init__(self,scene,rows,characters,seed,blocking=None):
        self.scene=scene;self.rows=rows;self.characters=characters;self.seed=seed
        self.plan=blocking or {};self.gaits={a['character']:Gait(a,scene['duration']) for a in scene['cast']}
        self.actors={a['character']:a for a in scene['cast']}
        self.blinks={}
        for i,k in enumerate(self.actors):
            r=random.Random(seed+79*i);times=[];t=r.uniform(.65,2.4)
            while t<scene['duration']:
                times.append((t,r.uniform(.13,.22)));t+=r.uniform(2.3,4.6)
            self.blinks[k]=times
    def sample(self,cid,t,sample,mouth,viseme):
        a=self.actors[cid];g=self.gaits[cid].sample(t);x,y,z=g['root'];facing=a.get('facing',1)
        # Emotion curves are authored holds, never random frame-to-frame expressions.
        plan=self.plan.get(cid,{});base=EMOTIONS[plan.get('start',a['emotion'])];goal=EMOTIONS[a['emotion']]
        emotion=lerp(base,goal,ease((t-.12)/1.1))
        for e in plan.get('emotions',[]):
            emotion=lerp(emotion,EMOTIONS[e['emotion']],pulse(t,e['from'],e['to'],e.get('ramp',.5)))
        own=None;other=None;reaction=0.;gesture=(0.,0.);accent=0.
        for r in self.rows:
            start,end=r['local_start'],r['local_end']
            if r['character']==cid:
                amt=pulse(t,start-.30,end+.55,.38)
                if amt:
                    own=r;gest=GESTURES.get(r.get('gesture','question'),GESTURES['rest'])
                    # Audio-driven emphasis modulates an authored semantic hand motion, not lip timing.
                    energy=r.get('energy')
                    if energy is not None:
                        j=int(clamp((t-start)*100,0,len(energy)-1));accent=float(energy[j])*amt
                    gesture=lerp(gesture,gest,amt*(.75+.25*accent))
            elif start-.20<=t<=end+.65:
                other=r;reaction=max(reaction,pulse(t,start-.20,end+.65,.55))
        gx=0.;gy=0.
        if other:
            ox=self.gaits[other['character']].root(t)[0][0]
            gx=clamp((ox-x)*facing/85,-1,1)*reaction
        elif own:
            others=[k for k in self.actors if k!=cid]
            if others:gx=clamp((self.gaits[others[0]].root(t)[0][0]-x)*facing/85,-1,1)*.64
        for look in plan.get('looks',[]):
            w=pulse(t,look['from'],look['to'],.32);gx=mix(gx,look['x'],w);gy=mix(gy,look['y'],w)
        blink=max((pulse(t,at,at+span,span*.40) for at,span in self.blinks[cid]),default=0.)
        breath=math.sin(TAU*t*.32+self.seed%5)*(.9+emotion[3]*.5)
        nod=math.sin(t*5.7)*reaction*1.4 + math.sin(t*4.1)*accent*1.9
        tilt=math.radians(emotion[6]+nod+gx*3)
        # Jaw shape driven solely by acoustic mouth aperture, including full MBP closure.
        jaw=clamp(mouth[1]*(1-mouth[5])/8)*3.7
        wind=math.sin(t*4.2+.3*self.seed)*2+math.sin(t*2.1)*2
        g.update({'emotion':emotion,'gaze':(gx,gy),'blink':blink,'breath':breath,'head_tilt':tilt,
                  'jaw':jaw,'gesture':gesture,'reaction':reaction,'accent':accent,'wind':wind,
                  'mouth':mouth,'viseme':viseme,'t':t,'facing':facing,'active':own is not None,
                  'torso_lean':emotion[7]+g['speed']*(10 if a['motion']=='run' else 3)})
        return g
