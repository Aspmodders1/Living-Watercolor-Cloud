"""Calibrated V24 cup grip and side approach.
Measured against the evaluated donor skin proxy. Exact bone lengths and
world-space prop path remain unchanged. No claim of full collision physics.
"""
from kinematics import *
DEFAULT=(-.1205,.0075,-.023,.072,.069,.063,.060,.067)
STANDOFF=(-.075,-.008,.0225)
def cup(t,duration=4.,origin=(0,0,0),params=DEFAULT,standoff=STANDOFF):
    origin=np.asarray(origin,float);base=origin+v(-.30,-.36,1.03)
    offset=v(*params[:3]);rest=origin+v(-.31,.02,.85)
    lift=origin+v(-.35,.005,1.135);raised=base+v(.09,-.015,.25)
    q=np.clip(t/duration,0,1)*4.
    # Transitions outside the tabletop: first raise the hand, establish
    # its grip orientation, then enter cup from the open side.
    def approach(u):
        pre=base+offset+v(*standoff)
        if u<.28:return lerp(rest,lift,smooth(u/.28))
        if u<.51:return lerp(lift,pre+v(0,0,.14),smooth((u-.28)/.23))
        if u<.67:return lerp(pre+v(0,0,.14),pre,smooth((u-.51)/.16))
        return lerp(pre,base+offset,smooth((u-.67)/.33))
    if q<1.05:
        u=q/1.05;goal=approach(u);prop=base;held=False;motion=u
    elif q<1.85:
        goal=lerp(base,raised,smooth((q-1.05)/.8))+offset;prop=None;held=True;motion=1.
    elif q<2.30:
        goal=raised+offset;prop=None;held=True;motion=1.
    elif q<3.10:
        goal=lerp(raised,base,smooth((q-2.3)/.8))+offset;prop=None;held=True;motion=1.
    else:
        u=(4-q)/.90;goal=approach(u);prop=base;held=False;motion=u
    w=float(smooth(motion/.49))
    direction=unit(lerp(v(-.08,0,-1),v(.74,-.67,0),w))
    across=unit(lerp(v(1,0,0),v(0,0,1),w))
    curl=.12+.88*w
    p,o,state=make_pose(origin,0,.945,hands={'R':goal},lean=.035,head_pitch=.10,curls={'R':(curl,direction,across)})
    virtual=state['R']['wrist']-offset
    if held:prop=virtual
    # Solve around a travelling virtual cup; this retains the calibrated
    # grasp shape during the lateral approach without chasing the real cup
    # through empty space. Each phalanx stays at its prescribed length.
    wrap=float(smooth(motion/.49))
    if wrap>0:
        for f in FINGERS:
            cur=p[f'{f}.1.R'][0].copy()
            for j,length in enumerate(FLENS[f],1):
                n=f'{f}.{j}.R';original=unit(p[n][1]-p[n][0])
                delta=cur[:2]-virtual[:2];r=float(np.linalg.norm(delta));targetr=params[3+FINGERS.index(f)]
                cs=(r*r+targetr*targetr-length*length)/(2*max(r*targetr,1e-7))
                theta=math.atan2(delta[1],delta[0])+(1 if f!='thumb' else -1)*math.acos(float(np.clip(cs,-1,1)))
                contact=np.array([virtual[0]+targetr*math.cos(theta),virtual[1]+targetr*math.sin(theta),cur[2]])
                dd=unit(lerp(original,unit(contact-cur),wrap));end=cur+dd*length
                p[n]=(cur,end);cur=end
    return p,o,state,np.asarray(prop),held,curl
