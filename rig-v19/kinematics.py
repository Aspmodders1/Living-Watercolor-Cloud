"""Original 3D rig mathematics: metres, Z up, character forward -Y.
No network, external assets or motion capture. Continuous poses sampled at any fps.
"""
import math
import numpy as np

UP=np.array([0.,0.,1.]); FWD=np.array([0.,-1.,0.]); X=np.array([1.,0.,0.])
def v(x=0,y=0,z=0):return np.array([x,y,z],float)
def unit(a):
    a=np.asarray(a,float);n=np.linalg.norm(a)
    return a/max(n,1e-9)
def smooth(u):
    u=np.clip(u,0,1);return u*u*u*(10+u*(-15+6*u))
def lerp(a,b,u):return np.asarray(a)*(1-u)+np.asarray(b)*u
def rz(a):
    c,s=math.cos(a),math.sin(a);return np.array([[c,-s,0],[s,c,0],[0,0,1.]])
def rx(a):
    c,s=math.cos(a),math.sin(a);return np.array([[1.,0,0],[0,c,-s],[0,s,c]])
def segment(start,end,pole,l1,l2):
    """Exact two-link IK, bounded to reachable annulus, with pole vector."""
    start,end,pole=map(np.asarray,(start,end,pole));d=end-start
    n=max(np.linalg.norm(d),1e-9);a=unit(d) if n>1e-8 else FWD
    dist=float(np.clip(n,abs(l1-l2)+1e-5,l1+l2-1e-5))
    e=start+a*dist;p=pole-start
    p=p-a*np.dot(p,a)
    if np.linalg.norm(p)<1e-7:
        p=UP-a*np.dot(UP,a)
        if np.linalg.norm(p)<1e-7:p=X-a*np.dot(X,a)
    p=unit(p);along=(l1*l1+dist*dist-l2*l2)/(2*dist)
    j=start+a*along+p*math.sqrt(max(0,l1*l1-along*along))
    return j,e
HIP_Z=.955; LEG1=.435;LEG2=.425; ANKLE=.095
ARM1=.285;ARM2=.268;HAND=.10
FINGERS=('index','middle','ring','little','thumb')
FLENS={'index':(.045,.029,.022),'middle':(.052,.034,.023),'ring':(.048,.031,.021),'little':(.037,.025,.019),'thumb':(.037,.026,.022)}
# Rig mapping: each bone stores its rest-head and rest-tail; the procedural
# controller supplies exact world endpoints. All children have an explicit parent.
def finger_chain(wrist,d,across,s,which,curl=0.,spread=0.):
    d=unit(d);across=unit(across-d*np.dot(across,d))
    # Back of palm faces cross(d,across); flex moves in the opposite direction.
    palm=-unit(np.cross(across,d))*s
    if which=='thumb':
        p=wrist+d*.028+across*(-s*.038)
        axis=unit(d*.58-across*s*.83);flex=unit(palm*.75+across*s*.4)
        bend=(.22+.60*curl,.25+.70*curl,.14+.45*curl)
    else:
        ofs={'index':-.031,'middle':-.010,'ring':.012,'little':.032}[which]*s
        p=wrist+d*(.084-abs(ofs)*.17)+across*ofs
        axis=unit(d+across*(ofs*5.4+spread*ofs*3.0))
        flex=unit(palm);bend=(.10+.98*curl,.08+1.18*curl,.06+.79*curl)
    out=[]
    for l,a in zip(FLENS[which],bend):
        axis=unit(axis*math.cos(a)+flex*math.sin(a))
        flex=unit(flex-axis*np.dot(flex,axis))
        q=p+axis*l;out.append((p,q));p=q
    return out
def make_pose(root=(0,0,0),yaw=0.,height=HIP_Z,feet=None,hands=None,lean=0.,twist=0.,head_yaw=0.,head_pitch=0.,curls=None):
    root=np.asarray(root,float);R=rz(yaw);Tc=rz(yaw+twist)@rx(lean)
    p=root+v(0,0,height);mid=p+Tc@v(0,0,.18);chest=mid+Tc@v(0,0,.22)
    neck=chest+Tc@v(0,0,.12);head=neck+Tc@v(0,0,.075)
    H=rz(yaw+twist+head_yaw)@rx(lean+head_pitch)
    P={'pelvis':(p,p+R@v(0,0,.11)),'spine':(p,mid),'chest':(mid,chest),'neck':(chest,head),'head':(head,head+H@v(0,0,.25))}
    # Explicit forward/across axes for rigid facial head and hand bones.
    orient={'pelvis':R,'spine':Tc,'chest':Tc,'neck':Tc,'head':H}
    states={}
    feet=feet or {};hands=hands or {};curls=curls or {}
    for s,side in ((1,'L'),(-1,'R')):
        hip=p+R@v(s*.126,0,-.015)
        foot=feet.get(side,(root+R@v(s*.13,0,ANKLE),True,0.))
        af, planted, pitch=foot[:3]
        foot_yaw=foot[3] if len(foot)==4 else yaw
        foot_rotation=rz(foot_yaw)@rx(pitch)
        knee,ankle=segment(hip,af,hip+R@v(s*.025,-1,-.2),LEG1,LEG2)
        toe=ankle+foot_rotation@v(0,-.16,-.035)
        # Explicit roll/yaw basis: shortest-vector rotation alone can twist
        # the shoe through a 180 degree body turn.
        orient['foot.'+side]=foot_rotation
        P['thigh.'+side]=(hip,knee);P['shin.'+side]=(knee,ankle);P['foot.'+side]=(ankle,toe)
        shoulder=chest+Tc@v(s*.219,0,-.014)
        # A modest natural resting elbow; wrist target at a reachable distance.
        default=shoulder+Tc@v(s*.082,.02,-.532)
        h=hands.get(side,default)
        elbow,wrist=segment(shoulder,h,shoulder+Tc@v(s*.17,.55,-.12),ARM1,ARM2)
        P['upper_arm.'+side]=(shoulder,elbow);P['forearm.'+side]=(elbow,wrist)
        if isinstance(curls.get(side),tuple):
            curl,dd,aa=curls[side]
            dd=unit(dd);aa=unit(aa-dd*np.dot(dd,aa))
        else:
            curl=curls.get(side,.12);dd=unit(wrist-elbow);aa=unit(R@X-dd*np.dot(R@X,dd))
        P['hand.'+side]=(wrist,wrist+dd*HAND)
        # Basis with bone local Y along palm, stable palm roll through arm poses.
        orient['hand.'+side]=np.stack((aa,dd,unit(np.cross(aa,dd))),axis=1)
        for f in FINGERS:
            for j,x in enumerate(finger_chain(wrist,dd,aa,s,f,curl)):
                P[f'{f}.{j+1}.{side}']=x
        states[side]={'planted':planted,'foot_target':np.asarray(af),'wrist_target':np.asarray(h),'ankle':ankle,'wrist':wrist}
    return P,orient,states
def parent_map():
    q={'pelvis':None,'spine':'pelvis','chest':'spine','neck':'chest','head':'neck'}
    for s in ('L','R'):
        q.update({f'thigh.{s}':'pelvis',f'shin.{s}':f'thigh.{s}',f'foot.{s}':f'shin.{s}',f'upper_arm.{s}':'chest',f'forearm.{s}':f'upper_arm.{s}',f'hand.{s}':f'forearm.{s}'})
        for f in FINGERS:
            for j in range(1,4):q[f'{f}.{j}.{s}']=f'hand.{s}' if j==1 else f'{f}.{j-1}.{s}'
    return q
REST,REST_ORIENT,_=make_pose(curls={'L':0.,'R':0.})
def locomotion(t,run=False,yaw=0.,origin=(0,0,0)):
    """World-space planted-foot gait. Stance endpoint is invariant in time;
    swing is quintic with lift and heel-toe roll. Running has a flight phase."""
    cycle=.77 if run else 1.18;stance=.40 if run else .62
    stride=.91 if run else .57;speed=stride/cycle
    R=rz(yaw);origin=np.asarray(origin,float);root=origin+R@v(0,-speed*t,0)
    feet={}; hands={}; ph=t/cycle
    # Sagittal pelvis progression continuous, small lateral transfer and vertical bob.
    root+=R@v(.023*math.sin(2*math.pi*ph),0,0)
    z=(.917 if run else .936)+(.032 if run else .016)*math.sin(4*math.pi*ph-.5)
    for s,side,offset in ((1,'L',0.),(-1,'R',.5)):
        x=ph+offset;k=math.floor(x);u=x-k
        touchdown_t=(k-offset)*cycle
        foot=origin+R@v(s*.136,-speed*touchdown_t-stride*stance*.5,ANKLE)
        if u<stance:
            pos=foot;planted=True; pitch=0.
        else:
            w=(u-stance)/(1-stance);pos=foot+R@v(0,-stride*smooth(w),(.165 if run else .095)*math.sin(math.pi*w)**2)
            planted=False;pitch=.27*math.sin(2*math.pi*w)
        feet[side]=(pos,planted,pitch)
        # Arms oppose legs; wrists move with torso, elbows solve automatically.
        swing=math.cos(2*math.pi*(ph+offset))
        hands[side]=root+R@v(s*.29,(-.18 if run else -.13)*swing, z+(.22 if run else -.02)+(.045 if run else .025)*math.sin(2*math.pi*(ph+offset)))
    return make_pose(root,yaw,z,feet,hands,lean=.105 if run else .035,twist=.09*math.sin(2*math.pi*ph),head_yaw=-.04*math.sin(2*math.pi*ph))
def sit(t,duration=2.,yaw=0.,origin=(0,0,0),stand=False):
    R=rz(yaw);origin=np.asarray(origin,float);u=smooth(t/duration);u=1-u if stand else u
    root=origin+R@v(0,.26*u,0);height=HIP_Z-.355*u
    feet={s:(origin+R@v(a*.14,-.075,ANKLE),True,0.) for s,a in [('L',1),('R',-1)]}
    hands={s:root+R@v(a*.23,-.31*u,.95-.20*u) for s,a in [('L',1),('R',-1)]}
    return make_pose(root,yaw,height,feet,hands,lean=.11+.21*math.sin(math.pi*u),head_pitch=-.06*u)
def turn(t,duration=2.,origin=(0,0,0),angle=math.pi):
    # Turn with brief foot lifts rather than sliding both planted soles.
    u=float(np.clip(t/duration,0,1));yaw=angle*smooth(u);origin=np.asarray(origin,float)
    feet={}
    for s,a,shift in [('L',1,0.),('R',-1,.5)]:
        q=np.clip((u-shift)*2,0,1);foot_yaw=angle*smooth(q);rot=rz(foot_yaw)
        # Each footprint stays aligned to its own step, not the turning torso.
        feet[s]=(origin+rot@v(a*.14,0,ANKLE)+v(0,0,.075*math.sin(math.pi*q)**2),not(0<q<1),0.,foot_yaw)
    return make_pose(origin,yaw,.925,feet,twist=.08*math.sin(math.pi*u),head_yaw=.12*math.sin(math.pi*u))
def cup(t,duration=4.,origin=(0,0,0)):
    """Right-hand reach, wrap, lift, hold, put down, release. Actual prop
    position constrained to the achieved wrist during the grip interval."""
    origin=np.asarray(origin,float);base=origin+v(-.30,-.36,1.03)
    # vertical cylindrical cup, radius .052; wrist at right (outside) of grip.
    gripoffset=v(-.113,.012,-.005);rest=origin+v(-.31,.02,.85)
    phases=[0,.8,1.05,1.85,2.30,3.10,3.30,4.]
    q=np.clip(t/duration,0,1)*4.
    raised=base+v(.09,-.015,.25)
    if q<.8:
        goal=lerp(rest,base+gripoffset,smooth(q/.8));curl=.12+.28*smooth(q/.8);held=False;prop=base
    elif q<1.05:
        goal=base+gripoffset;curl=.40+.60*smooth((q-.8)/.25);held=False;prop=base
    elif q<1.85:
        goal=lerp(base,raised,smooth((q-1.05)/.8))+gripoffset;curl=1.;held=True;prop=None
    elif q<2.30:
        goal=raised+gripoffset;curl=1.;held=True;prop=None
    elif q<3.10:
        goal=lerp(raised,base,smooth((q-2.3)/.8))+gripoffset;curl=1.;held=True;prop=None
    elif q<3.30:
        goal=base+gripoffset;curl=1.-.60*smooth((q-3.1)/.2);held=False;prop=base
    else:
        goal=lerp(base+gripoffset,rest,smooth((q-3.30)/.7));curl=.40-.28*smooth((q-3.30)/.7);held=False;prop=base
    w=smooth(min(q/.70,(4-q)/.70,1))
    direction=unit(lerp(v(-.08,0,-1),v(.74,-.67,0),w));across=unit(lerp(v(1,0,0),v(0,0,1),w))
    p,o,state=make_pose(origin,0,.945,hands={'R':goal},lean=.035,head_pitch=.10,curls={'R':(curl,direction,across)})
    if held:prop=state['R']['wrist']-gripoffset
    # During grip, fingers follow the cup's *real cylinder*, rather than
    # closing an arbitrary fist through the prop. Segment lengths are exact.
    wrap=float(smooth(min((q-.77)/.27,(3.34-q)/.24,1.)))
    if wrap>0:
        for f in FINGERS:
            start=p[f'{f}.1.R'][0].copy();cur=start.copy()
            for j,length in enumerate(FLENS[f],1):
                n=f'{f}.{j}.R';original=unit(p[n][1]-p[n][0])
                delta=cur[:2]-prop[:2];r=float(np.linalg.norm(delta));targetr=.069 if f!='thumb' else .070
                cs=(r*r+targetr*targetr-length*length)/(2*max(r*targetr,1e-7))
                theta=math.atan2(delta[1],delta[0])+(1 if f!='thumb' else -1)*math.acos(float(np.clip(cs,-1,1)))
                contact=np.array([prop[0]+targetr*math.cos(theta),prop[1]+targetr*math.sin(theta),cur[2]])
                dd=unit(lerp(original,unit(contact-cur),wrap));end=cur+dd*length
                p[n]=(cur,end);cur=end
    return p,o,state,np.asarray(prop),held,curl
def handshake(t,duration=2.6):
    """Two characters meet at a shared, reachable hand-contact point."""
    q=np.clip(t/duration,0,1);reach=smooth(min(q/.28,(1-q)/.28,1));point=v(0,0,1.12)+v(0,0,.024*math.sin(4*math.pi*q)*reach)
    a=v(-.49,0,0);b=v(.49,0,0);out=[]
    for root,yaw,side,d in [(a,math.pi/2,'R',X),(b,-math.pi/2,'R',-X)]:
        R=rz(yaw);rest=root+R@v(-.30,.02,.85)
        wrist=lerp(rest,point-d*.082,reach)
        dd=unit(lerp(v(0,0,-1),d,reach));aa=unit(lerp(R@X,UP,reach))
        out.append(make_pose(root,yaw,.94,hands={side:wrist},head_yaw=.06,curls={side:(.72*reach,dd,aa)}))
    return out,point,reach

def hug(t,duration=3.0):
    """Two-body embrace with paired back targets; stance anchors never translate.
    Forearms are solved independently; no whole-body image overlays."""
    q=np.clip(t/duration,0,1);u=float(smooth(min(q/.28,(1-q)/.28,1)))
    out=[]
    for root,yaw,sign in [(v(-.245,-.060,0),math.pi/2,1),(v(.245,.060,0),-math.pi/2,-1)]:
        R=rz(yaw);feet={s:(root+R@v(a*.14,0,ANKLE),True,0.) for s,a in [('L',1),('R',-1)]}
        hands={};curls={}
        for side,a in [('L',1),('R',-1)]:
            rest=root+R@v(a*.30,.015,.85)
            goal=v(sign*.30,sign*a*.145+sign*.05,1.20+.06*(a==sign))
            hands[side]=lerp(rest,goal,u)
            dd=unit(lerp(v(0,0,-1),v(sign*.1,-sign*a*.85,.08),u))
            across=unit(lerp(R@X,UP,u))
            curls[side]=(.30*u,dd,across)
        out.append(make_pose(root,yaw,.94,feet,hands,lean=.08*u,head_pitch=.05*u,head_yaw=.40*sign*u,curls=curls))
    return out,u

