"""Evaluate all 121 30 FPS grip poses against cup and table proxies."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from calibrate_grip import scene,points,gaps,summary,GROUPS,score
import numpy as np
import kinematics as K
import grip
from pose import pose_rig
def table_hits(a,ix,c):
    # Actual table top from demo.scene_setup: center [-.30,-.36,.923],
    # dimension .62,.52,.08; ignore bevel for conservative AABB.
    q=a[ix];lo=np.array([-.61,-.62,.883]);hi=np.array([.01,-.10,.963])
    return int(np.sum(np.all((q>lo+.002)&(q<hi-.002),axis=1)))
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    rig,ob,ids=scene();ix=np.unique(np.concatenate(list(ids.values())));frames=[]
    for t in np.linspace(0,4,121):
        rec={'t':float(t)}
        for k,fn in [('before',K.cup),('after',grip.cup)]:
            s=fn(float(t));pose_rig(rig,*s[:2]);a=points(ob)
            rec[k]={'groups':summary(gaps(a,s[3],ids)),'table_vertices':table_hits(a,ix,s[3]),'held':s[4]}
        frames.append(rec)
    stats={}
    for name,lo,hi in [('all',0,4),('approach',0,1.05),('hold',1.05,3.10),('release',3.10,4)]:
        stats[name]={}
        for k in ['before','after']:
            f=[x for x in frames if lo<=x['t']<=hi];g=[y for x in f for y in x[k]['groups'].values() if y['minimum_gap_mm'] is not None]
            stats[name][k]={'cup_vertex_frame_penetration_over_2mm':sum(x['penetration_over_2mm'] for x in g),'worst_radial_gap_mm':min(x['minimum_gap_mm'] for x in g) if g else None,'table_vertex_frames':sum(x[k]['table_vertices'] for x in f)}
    print(json.dumps(stats,indent=2),flush=True)
    Path(args.out).write_text(json.dumps({'stats':stats,'frames':frames,'sample_rate':30,'frame_count':121,'parameters':grip.DEFAULT,'standoff':grip.STANDOFF,'limits':'Pre-subdivision posed skin proxy vertices, conservative table-top AABB, outer cup radial profile, 2mm tolerance. No triangle, cloth, forearm, hollow-cup, floor, or continuous-time collision certification.'},indent=2))
    assert stats['all']['after']['cup_vertex_frame_penetration_over_2mm']==0 and stats['all']['after']['table_vertex_frames']==0, 'grip proxy regression'
if __name__=='__main__':main()
