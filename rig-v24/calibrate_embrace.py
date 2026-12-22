"""Deterministic held-contact fit against actual worn clothing, not donor only."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qa_visible_embrace import *
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    pair=characters(True);ids=None
    def trial(x):
        nonlocal ids
        st,u=E.pose(E.DURATION/2,params=x);animate(pair,st,E.DURATION/2,E.DURATION,u,0);bpy.context.view_layer.update()
        data=[snapshot(q[4]['visible'],ids is None) for q in pair]
        if ids is None:ids=[x[2] for x in data]
        trees=[BVHTree.FromPolygons(v.tolist(),f,all_triangles=False) for v,f,_ in data]
        ds=[gaps(data[k][0],data[1-k][0],trees[1-k],ids[k]['all']) for k in (0,1)]
        h=[d[ix['hand']] for d,ix in zip(ds,ids)]
        z=np.concatenate([d[ix['all']] for d,ix in zip(ds,ids)])*1000
        pen=np.maximum(-z-1.2,0);near=[int(sum((v>=-.002)&(v<=.004))) for v in h]
        # Both characters should touch; a zero-penetration miss isn't a hug.
        cost=float(.10*np.sum(pen**2)+3*np.max(pen)**2+sum(max(0,45-n)**2 for n in near)*.1)
        return cost,near,summary([z/1000]),len(trees[0].overlap(trees[1]))
    x=np.array(E.DEFAULT,float);x[1]=.18
    # Separate back depths may be independently adjusted via low/high lean
    # later; shared depth is the simple reusable first pass.
    best=trial(x);print('INITIAL',x.tolist(),best,flush=True)
    history=[]
    for span in (.222,.245,.265):
        for depth in (.145,.155,.165,.175,.185,.195):
            y=x.copy();y[1]=depth;y[2]=span;v=trial(y)
            if v[0]<best[0]:x=y;best=v;print('GRID',x.tolist(),best,flush=True)
    for m in (1.,.5,.25):
        for cycle in range(2):
            changed=False
            for i,delta in enumerate(np.array([.008,.008,.012,.020,.020])*m):
                for sg in (-1,1):
                    y=x.copy();y[i]+=sg*delta
                    if not [.285,.12,.19,1.23,1.05][i]<=y[i]<=[.34,.215,.285,1.34,1.16][i]:continue
                    v=trial(y)
                    if v[0]<best[0]-1e-6:x=y;best=v;changed=True;print('STEP',x.tolist(),best,flush=True)
            if not changed:break
        history.append({'params':x.tolist(),'cost':best[0],'hand_near_each':best[1],'all':best[2],'overlap_pairs':best[3]})
    Path(a.out).write_text(json.dumps({'parameters':x.tolist(),'result':best,'history':history},indent=2))
if __name__=='__main__':main()
