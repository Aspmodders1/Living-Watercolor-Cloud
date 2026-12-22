"""Evaluate both arm and hand regions for an original embrace."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qa_interaction import *
from body import repaired
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--calibrate',action='store_true');p.add_argument('--side',action='store_true');args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    pair,_,faces=scene();_,w,_=repaired()
    ids=np.array([i for i,row in enumerate(w) if sum(v for k,v in row.items() if k.startswith(('hand.','index.','middle.','ring.','little.','thumb.','forearm.','upper_arm.')))>.5],int)
    hand=np.array([sum(v for k,v in w[i].items() if k.startswith(('hand.','index.','middle.','ring.','little.','thumb.')))>.5 for i in ids])
    # Hand contact matters; other arm intersections are not desired.
    def metrics(d):
        h=np.concatenate([x[hand] for x in d]);a=np.concatenate([x[~hand] for x in d])
        return {'hand':summary([h]),'arm':summary([a])}
    def score(d):
        h=np.concatenate([x[hand] for x in d])*1000;a=np.concatenate([x[~hand] for x in d])*1000
        hp=np.maximum(-h-2,0);ap=np.maximum(-a-2,0);closest=np.sort(np.abs(h))[:50]
        m=metrics(d)
        return float(.12*np.sum(hp**2)+.12*np.sum(ap**2)+max(hp.max(),ap.max())**2*2+np.mean(np.maximum(closest-4,0)**2)*2+max(0,30-m['hand']['near_contact_vertices'])**2*.15)
    fn=I.side_hug if args.side else I.hug
    def trial(x):return evaluate(pair,ids,faces,fn(1.5,params=x)[0])
    baseline=evaluate(pair,ids,faces,K.hug(1.5)[0]);print('BASE',metrics(baseline),score(baseline),flush=True)
    x=np.array(I.SIDE_HUG if args.side else I.HUG_DEFAULT);best=score(trial(x));print('INITIAL',metrics(trial(x)),best,flush=True)
    history=[]
    if args.calibrate:
        for m in (1,.5,.25):
            for n in range(2):
                change=False
                steps=[.015,.015,.020,.035,.035] if args.side else [.015,.012,.020,.035,.035,.015]
                for i,step in enumerate(np.array(steps)*m):
                    for sign in (-1,1):
                        y=x.copy();y[i]+=step*sign
                        lo=[.26,.08,.16,1.20,1.04] if args.side else [.175,.06,.10,1.22,1.04,.04]
                        hi=[.34,.23,.32,1.40,1.22] if args.side else [.26,.19,.24,1.40,1.22,.12]
                        if not lo[i]<=y[i]<=hi[i]:continue
                        v=score(trial(y))
                        if v<best-1e-6:x=y;best=v;change=True
                if not change:break
            history.append({'parameters':x.tolist(),'score':best});print(history[-1],metrics(trial(x)),flush=True)
    frames=[]
    for t in np.linspace(0,3.,91):
        a=evaluate(pair,ids,faces,K.hug(float(t))[0]);b=evaluate(pair,ids,faces,fn(float(t),params=x)[0])
        frames.append({'t':float(t),'before':metrics(a),'after':metrics(b)})
    result={'parameters':x.tolist(),'baseline_hold':metrics(baseline),'new_hold':metrics(trial(x)),'history':history,'frames':frames,'limits':'Sampled donor arm and hand vertices to full opposing donor surface with horizontal parity confirmation. Does not measure clothing, head, legs, or continuous-time collision.'}
    print('FINAL',result['parameters'],result['new_hold'],flush=True);Path(args.out).write_text(json.dumps(result,indent=2))
if __name__=='__main__':main()
