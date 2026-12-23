"""Original frontal two-arm embrace; world-space hand paths and step anchors.
No torso teleport: all four arms retain the original bone lengths.
"""
import math
import numpy as np
import kinematics as K
from embrace import ramp
DURATION=5.2
# half-gap, y-stagger, high/low wrist z, high/low back clearance,
# high/low wrist side, high/low elbow height, reach-lane radius,
# high/low palm tangent angle, then four back and four side offsets
# ordered A-L, A-R, B-L, B-R. Values are metres except angles.
DEFAULT=(0.205, 0.075, 1.363, 1.117, 0.065, 0.065, 0.265, 0.235, 0.56, -0.52, 0.36, 0.73, 0.82, -0.018, -0.02025, -0.009, -0.009, -0.0135, -0.01575, -0.009, -0.0045)
def pose(t,duration=DURATION,params=DEFAULT):
    gap,stagger,high,low,back_high,back_low,lat_high,lat_low,pole_high,pole_low,lane,out_high,out_low=params[:13]
    offsets=params[13:] if len(params)>13 else (0.,)*8
    q=np.clip(t/duration,0,1);u=float(np.clip(min(q/.37,(1-q)/.33,1),0,1))
    move=ramp(u,.18,.72)
    out=[]
    for sign in (1,-1):
        high_arm=sign==1;z=high if high_arm else low
        back=back_high if high_arm else back_low
        lat=lat_high if high_arm else lat_low
        pole_z=pole_high if high_arm else pole_low
        yaw=sign*math.pi/2;R=K.rz(yaw)
        initial=K.v(-sign*.43,-sign*stagger/2,0);final=K.v(-sign*gap,-sign*stagger/2,0)
        root=K.lerp(initial,final,move);partner=K.v(-root[0],-root[1],0)
        feet={}
        for s,a in [('L',1),('R',-1)]:
            # The two feet translate sequentially; knees absorb transfer.
            step=float(np.clip((u-(.13 if a==sign else .39))/.38,0,1))
            k=float(K.smooth(step));f=K.lerp(initial,final,k)+R@K.v(a*.14,0,K.ANKLE)+K.v(0,-sign*.035,0)
            f[2]+=.055*math.sin(math.pi*step)**2
            feet[s]=(f,not 0<step<1,0.)
        hip=.946-.03*math.sin(math.pi*move)**2
        p,o,st=K.make_pose(root,yaw,hip,feet=feet,head_pitch=.045*ramp(u,.45,1),head_yaw=.18*sign*ramp(u,.45,1))
        for side,s in [('L',1),('R',-1)]:
            ix=(0 if sign==1 else 2)+(0 if s==1 else 1)
            local_back=back+offsets[ix];local_lat=lat+offsets[ix+4]
            sy=sign*s;shoulder=p['upper_arm.'+side][0];rest=st[side]['wrist'].copy()
            alt=.012*s # small height difference across hands
            pre=root+K.v(sign*.07,sy*lane,z+alt+(.045 if high_arm else -.05))
            carry=partner+K.v(sign*(local_back+.022),sy*lane,z+alt+(.04 if high_arm else -.035))
            dest=partner+K.v(sign*local_back,sy*local_lat,z+alt)
            if u<.30:goal=K.lerp(rest,pre,ramp(u,0,.30))
            elif u<.75:goal=K.lerp(pre,carry,ramp(u,.30,.75))
            else:goal=K.lerp(carry,dest,ramp(u,.75,1))
            pole=shoulder+K.v(sign*.03,sy*.60,pole_z)
            elbow,wrist=K.segment(shoulder,goal,pole,K.ARM1,K.ARM2)
            # Face the palm inward to the partner's back only after reaching.
            a=ramp(u,.10,.40);b=ramp(u,.62,.96)
            dd=K.unit(K.lerp(K.unit(wrist-elbow),K.v(sign,0,0),a))
            dd=K.unit(K.lerp(dd,K.v(sign*(out_high if high_arm else out_low),-sy,0),b))
            aa=K.unit(K.lerp(R@K.X,K.UP,ramp(u,.15,.65)))
            aa=K.unit(aa-dd*(aa@dd))
            if np.linalg.norm(aa)<.1:aa=K.unit(K.UP-dd*(K.UP@dd))
            p['upper_arm.'+side]=(shoulder,elbow);p['forearm.'+side]=(elbow,wrist)
            p['hand.'+side]=(wrist,wrist+dd*K.HAND);o['hand.'+side]=np.stack((aa,dd,K.unit(np.cross(aa,dd))),axis=1)
            for f in K.FINGERS:
                for j,seg in enumerate(K.finger_chain(wrist,dd,aa,s,f,.10-.04*b),1):p[f'{f}.{j}.{side}']=seg
            st[side].update(wrist_target=goal,wrist=wrist)
        out.append((p,o,st))
    return out,u
