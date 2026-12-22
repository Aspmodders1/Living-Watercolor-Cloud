"""V24 two-person contact choreography; shared world-space gesture targets."""
import math
import numpy as np
import kinematics as K
# wrist inset, palm lateral offset, curl, inward yaw, hand roll, pitch
DEFAULT=(.081,-.036,.28,0.,.03,0.)
def handshake(t,duration=2.6,params=DEFAULT,standoff=.09):
    inset,sep,curl,az,roll,pitch=params
    q=float(np.clip(t/duration,0.,1.))
    u=min(q/.29,(1-q)/.29,1.)
    u=float(np.clip(u,0,1))
    # Smooth reach with orientation established away from the shared hand
    # contact point; final lateral approach and mirrored release.
    orient=float(K.smooth(u/.55))
    reach=float(K.smooth(u))
    center=K.v(0,0,1.12+.014*math.sin(4*math.pi*q)*float(K.smooth((u-.65)/.35)))
    out=[]
    for sign in (1,-1):
        yaw=sign*math.pi/2;R=K.rz(yaw);root=K.v(-sign*.49,0,0)
        rest=root+R@K.v(-.30,.02,.85)
        dest=center+K.v(-sign*inset,sign*sep,0)
        dir0=K.unit(K.v(sign*math.cos(az),sign*math.sin(az),pitch))
        up=K.UP-dir0*(K.UP@dir0);up=K.unit(up)
        across=K.unit(up*math.cos(roll)+np.cross(dir0,up)*math.sin(roll))
        pre=dest+K.v(-sign*standoff,-sign*.055,.020)
        wide=dest+K.v(0,-sign*.055,0)
        if u<.55:goal=K.lerp(rest,pre,K.smooth(u/.55))
        elif u<.78:goal=K.lerp(pre,wide,K.smooth((u-.55)/.23))
        else:goal=K.lerp(wide,dest,K.smooth((u-.78)/.22))
        d=K.unit(K.lerp(K.v(0,0,-1),dir0,orient))
        aa=K.unit(K.lerp(R@K.X,across,orient))
        # head tracks the other character rather than turning with the hand.
        out.append(K.make_pose(root,yaw,.952+.009*reach,hands={'R':goal},head_yaw=.035*sign*reach,head_pitch=.055*reach,curls={'R':(.12+(curl-.12)*orient,d,aa)}))
    return out,center,reach

HUG_DEFAULT=(.18625,.11,.183,1.22375,1.0825,.045)
def hug(t,duration=3.,params=HUG_DEFAULT):
    """Two-character side-wrapping embrace with separate elbow poles.
    The wrist targets are on the partner's back/side, not inside a torso.
    """
    gap,back,lateral,high,low,stagger=params
    q=float(np.clip(t/duration,0,1));u=float(K.smooth(min(q/.32,(1-q)/.32,1)))
    out=[]
    for sign in (1,-1):
        yaw=sign*math.pi/2;R=K.rz(yaw)
        root=K.v(-sign*gap,-sign*stagger,0)
        feet={side:(root+R@K.v(a*.14,0,K.ANKLE),True,0.) for side,a in [('L',1),('R',-1)]}
        p,o,st=K.make_pose(root,yaw,.955,feet=feet,lean=.026*u,head_pitch=.025*u,head_yaw=.28*sign*u)
        for side,a in [('L',1),('R',-1)]:
            shoulder=p['upper_arm.'+side][0];rest=st[side]['wrist'].copy()
            target=K.v(sign*(gap+back),sign*stagger+sign*a*lateral,high if side=='L' else low)
            goal=K.lerp(rest,target,u)
            pole=shoulder+K.v(sign*.16,sign*a*.63,-.12)
            elbow,wrist=K.segment(shoulder,goal,pole,K.ARM1,K.ARM2)
            p['upper_arm.'+side]=(shoulder,elbow);p['forearm.'+side]=(elbow,wrist)
            dd=K.unit(K.lerp(K.unit(wrist-elbow),K.v(0,-sign*a,.03),u))
            aa=K.unit(K.lerp(R@K.X,K.UP,u));aa=K.unit(aa-dd*(aa@dd))
            p['hand.'+side]=(wrist,wrist+dd*K.HAND)
            o['hand.'+side]=np.stack((aa,dd,K.unit(np.cross(aa,dd))),axis=1)
            for f in K.FINGERS:
                for j,seg in enumerate(K.finger_chain(wrist,dd,aa,a,f,.12+.12*u),1):p[f'{f}.{j}.{side}']=seg
            st[side]['wrist_target']=goal;st[side]['wrist']=wrist
        out.append((p,o,st))
    return out,u

SIDE_HUG=(.306,.125,.245,1.27,1.09)
def side_hug(t,duration=3.,params=SIDE_HUG):
    """A friendly one-arm-per-character side embrace; shoulder and waist heights
    differ. Arms first move behind the body, then around the partner."""
    gap,back,span,high,low=params
    q=float(np.clip(t/duration,0,1));u=float(np.clip(min(q/.34,(1-q)/.34,1),0,1));s=float(K.smooth(u))
    out=[]
    for sign in (1,-1):
        root=K.v(-sign*gap,0,0);side='L' if sign==1 else 'R'
        p,o,st=K.make_pose(root,0,.958,head_yaw=.24*sign*s,head_pitch=.025*s)
        shoulder=p['upper_arm.'+side][0];rest=st[side]['wrist'].copy()
        z=high if sign==1 else low
        dest=K.v(sign*span,back,z)
        first=K.v(-sign*.035,.21,.91);second=K.v(-sign*.035,.235,z)
        if u<.34:goal=K.lerp(rest,first,K.smooth(u/.34))
        elif u<.66:goal=K.lerp(first,second,K.smooth((u-.34)/.32))
        else:goal=K.lerp(second,dest,K.smooth((u-.66)/.34))
        pole=shoulder+K.v(-sign*.035,.65,-.12 if sign==-1 else .14)
        elbow,wrist=K.segment(shoulder,goal,pole,K.ARM1,K.ARM2)
        p['upper_arm.'+side]=(shoulder,elbow);p['forearm.'+side]=(elbow,wrist)
        w=float(K.smooth(u/.64))
        dd=K.unit(K.lerp(K.unit(wrist-elbow),K.v(sign,0,0),w))
        aa=K.unit(K.lerp(K.X,K.UP,w));aa=K.unit(aa-dd*(aa@dd))
        o['hand.'+side]=np.stack((aa,dd,K.unit(np.cross(aa,dd))),axis=1)
        p['hand.'+side]=(wrist,wrist+dd*K.HAND)
        for f in K.FINGERS:
            for j,seg in enumerate(K.finger_chain(wrist,dd,aa,sign,f,.10+.12*w),1):p[f'{f}.{j}.{side}']=seg
        st[side]['wrist_target']=goal;st[side]['wrist']=wrist
        out.append((p,o,st))
    return out,s
