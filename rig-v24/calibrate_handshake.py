"""Seek palm-and-finger contact, not merely a fist-to-fist hit."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qa_interaction import *
from body import repaired
import itertools,argparse
p=argparse.ArgumentParser();p.add_argument("--out",required=True);args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
pair,ids,faces=scene();_,w,_=repaired()
palm=np.array([sum(v for k,v in w[i].items() if k=='hand.R')>.5 for i in ids])
print('palm vertices',sum(palm),flush=True)
def evaluate_params(x):
    d=evaluate(pair,ids,faces,I.handshake(1.3,params=x)[0])
    a=np.concatenate(d)*1000;p=np.concatenate([i[palm] for i in d])*1000
    near_p=int(sum((p>=-2)&(p<=4)));near_f=int(sum((a>=-2)&(a<=4)))-near_p
    value=objective(d)+max(0,32-near_p)**2*.22+max(0,25-near_f)**2*.15
    # Prefer a palm overlap and side separation that are visually recognizable
    # rather than the low-risk fingertip contact found by the prior solver.
    value+=max(0,x[0]-.077)**2*1e5
    return value,near_p,near_f,summary(d)
candidates=[]
for inset,sep,curl,pitch in itertools.product([.051,.061,.071,.081],[-.018,-.027,-.036],[.28,.48,.68],[0,.15]):
    x=np.array([inset,sep,curl,0.,0.,pitch])
    v=evaluate_params(x)
    candidates.append((v[0],x,v))
candidates.sort(key=lambda e:e[0]);print('BEST GRID',[(a,b.tolist(),c) for a,b,c in candidates[:5]],flush=True)
best,x,metrics=candidates[0]
for m in (1.,.5,.25):
    for n in range(3):
        change=False
        for i,step in enumerate(np.array([.006,.006,.12,.10,.12,.08])*m):
            for sign in (-1,1):
                q=x.copy();q[i]+=step*sign
                if not ([.045,-.065,.05,-.35,-.5,-.20][i]<=q[i]<=[.09,-.008,.95,.35,.5,.35][i]):continue
                v=evaluate_params(q)
                if v[0]<best-1e-6:best,x,metrics=v[0],q,v;change=True
        if not change:break
    print('STEP',m,best,x.tolist(),metrics,flush=True)
Path(args.out).write_text(json.dumps({'params':x.tolist(),'summary':metrics},indent=2))
