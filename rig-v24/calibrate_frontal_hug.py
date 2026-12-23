"""Deterministic held pose calibration on the actual four hands and worn panels."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qa_frontal_hug import *
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--start',nargs='+',type=float,default=F.DEFAULT);a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    qa=Audit()
    def trial(x):
        m,d,_=qa.measure(F.DURATION/2,x)
        z=np.concatenate([v[ix['all']] for v,ix in zip(d,qa.ids)])*1000
        pen=np.maximum(-z-.3,0)
        h=[v['near_contact_vertices'] for v in m['hands']]
        clearance=[max(0,float(np.min(v[ix]))*1000-2.0) for v,rows in zip(d,qa.hands) for ix in rows]
        # Admit only safely near contact. Score each hand rather than the sum.
        cost=float(.04*np.sum(pen**2)+4*np.max(pen)**2+sum(max(0,20-n)**2 for n in h)*.2+m['overlap_face_pairs']*.25+sum(c*c for c in clearance)*.8)
        return cost,h,m['all']['penetrations_over_2mm'],m['all']['minimum_gap_mm'],m['overlap_face_pairs']
    x=np.array(a.start,float);best=trial(x);print('INIT',x.tolist(),best,flush=True)
    # The four wrists' offsets can be adjusted independently.
    for scale in (1.,.5,.25):
        for cycle in range(2):
            change=False
            for i in list(range(13,21))+[2,3,8,9,11,12]:
                step=(.012 if i<13 else .009)*scale
                if i in (8,9,11,12):step*=5
                for s in (-1,1):
                    y=x.copy();y[i]+=s*step
                    if i>=13 and abs(y[i])>.075:continue
                    if i==2 and not 1.35<=y[i]<=1.44:continue
                    if i==3 and not 1.07<=y[i]<=1.22:continue
                    v=trial(y)
                    if v[0]<best[0]-1e-6:
                        x=y;best=v;change=True;print('STEP',x.tolist(),best,flush=True)
                if best[0]<.0001:break
            if not change or best[0]<.0001:break
        if best[0]<.0001:break
    Path(a.out).write_text(json.dumps({'params':x.tolist(),'metrics':best},indent=2));print('FINAL',x.tolist(),best,flush=True)
if __name__=='__main__':main()
