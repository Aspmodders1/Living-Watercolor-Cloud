"""Numerical motion diagnostics; not a subjective animation quality score."""
import sys,json,argparse
from pathlib import Path
import numpy as np
import frontal_hug as F
import kinematics as K

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args()
    last=None;speed=[];angles=[];error=0.
    for t in np.linspace(0,F.DURATION,157):
        st,_=F.pose(float(t))
        for i,(pos,orient,_) in enumerate(st):
            for side in ('L','R'):
                for n,l in [('upper_arm',K.ARM1),('forearm',K.ARM2),('hand',K.HAND)]:
                    a,b=pos[n+'.'+side];error=max(error,abs(float(np.linalg.norm(b-a))-l))
                if last:
                    prev=last[i];name='hand.'+side
                    v=float(np.linalg.norm(pos[name][0]-prev[0][name][0])*30)
                    d=prev[1][name].T@orient[name];ang=float(np.degrees(np.arccos(np.clip((np.trace(d)-1)/2,-1,1))))
                    speed.append((v,float(t),i,side));angles.append((ang,float(t),i,side))
        last=st
    out={'poses':157,'max_bone_length_error_m':error,'max_wrist_speed_mps':max(speed)[0],'max_hand_rotation_deg_per_sample':max(angles)[0],
         'fastest_wrist_sample':max(speed),'largest_hand_rotation_sample':max(angles),
         'limits':'Sampled pose endpoints and hand orientation; fast wrist turns still need visual polish, no naturalness certification.'}
    Path(args.out).write_text(json.dumps(out,indent=2));print(out)
    assert error<1e-7
if __name__=='__main__':main()
