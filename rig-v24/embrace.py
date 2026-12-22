"""Staged friendly side embrace: planted steps, offset arm lanes, relaxed fingers.
Coordinates are world metres; the V24.3 hold is retained as a measurable anchor.
"""
import math
import numpy as np
import kinematics as K

DURATION=4.8
DEFAULT=(.298,.166,.222,1.29,1.11,.44,.32,.24)
def ramp(x,a,b):
    return float(K.smooth((x-a)/(b-a)))

def pose(t,duration=DURATION,params=DEFAULT):
    gap,back,span,high,low,startgap,lane,raise_x=params
    t=float(np.clip(t,0,duration));q=t/duration
    # Approach has a slightly longer weight transfer than the release.
    u=float(np.clip(min(q/.36,(1-q)/.32,1),0,1))
    step=ramp(u,.06,.66)
    out=[]
    for sign in (1,-1):
        side='L' if sign==1 else 'R';z=high if sign==1 else low
        initial=K.v(-sign*startgap,0,0);final=K.v(-sign*gap,0,0)
        root=K.lerp(initial,final,step)
        feet={}
        for a,s in [(1,'L'),(-1,'R')]:
            inner=a==sign
            v=float(np.clip((u-(.02 if inner else .35))/(.34 if inner else .32),0,1))
            k=float(K.smooth(v));foot=K.lerp(initial,final,k)+K.v(a*.13,0,K.ANKLE+.038*math.sin(math.pi*v)**2)
            feet[s]=(foot,not 0<v<1,0.)
        hip=.958-.026*math.sin(math.pi*step)**2
        p,o,st=K.make_pose(root,0,hip,feet=feet,head_yaw=.24*sign*ramp(u,.22,.80),head_pitch=.025*ramp(u,.22,.8))
        shoulder=p['upper_arm.'+side][0];rest=st[side]['wrist'].copy()
        # Stage separation: establish depth before lifting, lift in separate
        # vertical lanes, cross behind the other person, then settle to contact.
        r=ramp(u,.03,.25)
        depth=lane+(.085 if sign==1 else -.035)
        lift=z+(.055 if sign==1 else -.035)
        pre=root+K.v(sign*.28,depth,.87)
        raised=root+K.v(sign*raise_x,depth,lift)
        carry=K.v(sign*span,depth,lift)
        dest=K.v(sign*span,back,z)
        if u<.25:goal=K.lerp(rest,pre,r)
        elif u<.52:goal=K.lerp(pre,raised,ramp(u,.25,.52))
        elif u<.79:goal=K.lerp(raised,carry,ramp(u,.52,.79))
        else:goal=K.lerp(carry,dest,ramp(u,.79,1))
        pole=shoulder+K.v(-sign*.035,.65,-.12 if sign==-1 else .14)
        elbow,wrist=K.segment(shoulder,goal,pole,K.ARM1,K.ARM2)
        w=ramp(u,.37,.62)
        dd=K.unit(K.lerp(K.unit(wrist-elbow),K.v(sign,0,0),w))
        aa=K.unit(K.lerp(K.X,K.UP,w));aa=K.unit(aa-dd*(aa@dd))
        p['upper_arm.'+side]=(shoulder,elbow);p['forearm.'+side]=(elbow,wrist)
        o['hand.'+side]=np.stack((aa,dd,K.unit(np.cross(aa,dd))),axis=1)
        p['hand.'+side]=(wrist,wrist+dd*K.HAND)
        curl=.10+.12*w
        for f in K.FINGERS:
            for j,seg in enumerate(K.finger_chain(wrist,dd,aa,sign,f,curl),1):p[f'{f}.{j}.{side}']=seg
        st[side].update(wrist_target=goal,wrist=wrist)
        out.append((p,o,st))
    return out,u
