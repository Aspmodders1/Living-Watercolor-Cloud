"""V24 relaxed-arm walk using the original world-space foot targets."""
import math
import numpy as np
import kinematics as K
def walk(t):
    old,orient,states=K.locomotion(t)
    root=old['pelvis'][0].copy();height=root[2]+.007;root[2]=0.
    ph=t/1.18
    feet={}
    hands={}
    for side,sgn,ofs in [('L',1,0.),('R',-1,.5)]:
        _,toe=old['foot.'+side];ankle=old['foot.'+side][0]
        d=toe-ankle;p=math.atan2(-d[2],-d[1])-math.atan2(.035,.16)
        feet[side]=(states[side]['foot_target'],states[side]['planted'],p)
        swing=math.cos(2*math.pi*(ph+ofs))
        hands[side]=root+K.v(sgn*.29,-.105*swing,height-.105+.019*math.sin(2*math.pi*(ph+ofs)))
    twist=.065*math.sin(2*math.pi*ph)
    pose=K.make_pose(root,0,height,feet,hands,lean=.018,twist=twist,head_yaw=-.03*math.sin(2*math.pi*ph))
    curls={}
    for side in ('L','R'):
        elbow,wrist=pose[0]['forearm.'+side];d=K.unit(wrist-elbow)
        across=K.unit(K.FWD-d*(K.FWD@d))
        curls[side]=(.18,d,across)
    return K.make_pose(root,0,height,feet,hands,lean=.018,twist=twist,head_yaw=-.03*math.sin(2*math.pi*ph),curls=curls)
