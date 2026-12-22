"""Measured phase-by-phase donor audit of the embrace and foot trajectories."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qa_interaction import *
import embrace as E
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--fps',type=float,default=30);p.add_argument('--params',type=float,nargs=8,default=E.DEFAULT);p.add_argument('--verify',action='store_true');a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    pair,_,faces=scene();_,w,_=repaired()
    ids=np.array([i for i,row in enumerate(w) if sum(v for k,v in row.items() if k.startswith(('hand.','index.','middle.','ring.','little.','thumb.','forearm.','upper_arm.')))>.5],int)
    hand=np.array([sum(v for k,v in w[i].items() if k.startswith(('hand.','index.','middle.','ring.','little.','thumb.')))>.5 for i in ids])
    frames=[];last=None;max_foot_slide=0;max_ankle_slide=0;max_arm_speed=0
    for i,t in enumerate(np.linspace(0,E.DURATION,round(E.DURATION*a.fps)+1)):
        st,u=E.pose(float(t),params=a.params);d=evaluate(pair,ids,faces,st)
        h=summary([x[hand] for x in d]);b=summary([x[~hand] for x in d])
        if last:
            dt=t-last[0]
            for prev,s in zip(last[1],st):
                for side in ('L','R'):
                    if prev[2][side]['planted'] and s[2][side]['planted']:
                        max_foot_slide=max(max_foot_slide,float(np.linalg.norm(prev[2][side]['foot_target']-s[2][side]['foot_target'])))
                        max_ankle_slide=max(max_ankle_slide,float(np.linalg.norm(prev[2][side]['ankle']-s[2][side]['ankle'])))
                    max_arm_speed=max(max_arm_speed,float(np.linalg.norm(prev[0]['hand.'+side][0]-s[0]['hand.'+side][0])/dt))
        last=(t,st);frames.append({'t':float(t),'progress':u,'hand':h,'arm':b})
        if i%max(1,round(a.fps/3))==0: print(i,round(u,3),h['penetrations_over_2mm'],b['penetrations_over_2mm'],h['near_contact_vertices'],flush=True)
    out={'parameters':list(a.params),'poses':len(frames),'hand_total':sum(x['hand']['penetrations_over_2mm'] for x in frames),'arm_total':sum(x['arm']['penetrations_over_2mm'] for x in frames),'worst_hand_mm':min(x['hand']['minimum_gap_mm'] for x in frames),'worst_arm_mm':min(x['arm']['minimum_gap_mm'] for x in frames),'held_contact_min':min(x['hand']['near_contact_vertices'] for x in frames if x['progress']>.999),'max_planted_target_slide_m':max_foot_slide,'max_planted_ankle_slide_m':max_ankle_slide,'max_sampled_wrist_speed_mps':max_arm_speed,'frames':frames}
    Path(a.out).write_text(json.dumps(out,indent=2));print({k:v for k,v in out.items() if k!='frames'},flush=True)
    if a.verify:
        assert out['poses']==145 and out['hand_total']==out['arm_total']==0
        assert out['max_planted_ankle_slide_m']<.001
if __name__=='__main__':main()
