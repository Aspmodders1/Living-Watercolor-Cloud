"""CC0 donor body adaptation to project rest rig. Data and math only.
No render of unclothed donor; use clothed body assembly for visual QA."""
import json,sys,math
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rig-v19'))
import kinematics as K
D=json.loads((HERE/'assets/body-donor.json').read_text())
BONES=D['bones']
def convert(p):
    x,y,z=np.moveaxis(np.asarray(p,float),-1,0)
    return np.stack((x,-z,y),axis=-1)
SRC=convert(D['vertices'])
ANCHORS={n:convert(v) for n,v in D['anchors'].items()}
def align(a,b):
    """Proper rotation sending normalized a onto b, robust at 180 degrees."""
    a=K.unit(a);b=K.unit(b);d=float(np.clip(a@b,-1,1));c=np.cross(a,b)
    if d>1-1e-10:return np.eye(3)
    if d< -1+1e-10:
        x=K.unit(np.cross(a,[1,0,0] if abs(a[0])<.8 else [0,1,0]))
        return 2*np.outer(x,x)-np.eye(3)
    x,y,z=c;M=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    return np.eye(3)+M+M@M/(1+d)
def basis(direction,across):
    y=K.unit(direction);x=K.unit(across-y*(y@across));z=K.unit(np.cross(x,y));return np.stack([x,y,z],axis=1)
def transforms():
    mats={}
    for name in BONES:
        a,b=ANCHORS[name];A,B=K.REST[name]
        src=b-a;dst=B-A
        leng=float(np.linalg.norm(dst)/np.linalg.norm(src))
        if name.startswith('hand.'):
            side=name[-1]
            across=ANCHORS['little.1.'+side][0]-ANCHORS['index.1.'+side][0]
            target_across=K.REST['little.1.'+side][0]-K.REST['index.1.'+side][0]
            rot=basis(dst,target_across)@basis(src,across).T
        else:rot=align(src,dst)
        # Keep radius plausible rather than stretching hand thickness along
        # with the longitudinal segment. Anatomical donor units are dm.
        radial=float(np.clip(leng,.095,.16))
        if name in ('pelvis','spine','chest','neck','head'):radial=.125
        if name=='head':radial=.16
        d=K.unit(src);L=rot@(radial*np.eye(3)+(leng-radial)*np.outer(d,d))
        # V23 head is shifted 5.5 cm relative to the legacy skeleton.
        if name=='head':A=A+np.array([0,0,.055])
        mats[name]=(L,A-L@a)
    return mats
def adapt():
    mats=transforms();new=np.zeros_like(SRC);weights=[]
    for i,entries in enumerate(D['weights']):
        w={BONES[k]:float(v) for k,v in entries if v>0};total=sum(w.values())
        if not total:raise ValueError('empty donor vertex weights')
        w={k:x/total for k,x in w.items()};weights.append(w)
        new[i]=sum((x*(mats[k][0]@SRC[i]+mats[k][1]) for k,x in w.items()),np.zeros(3))
    return new,weights
def audit():
    q,w=adapt();assert np.all(np.isfinite(q))
    assert len(q)==len(D['source_ids'])==9175 and len(D['faces'])==9148
    assert len(set(D['source_ids']))==len(q)
    assert set(BONES)==set(K.REST)
    assert all(abs(sum(x.values())-1)<1e-9 and min(x.values())>=0 for x in w)
    transforms_=transforms();errors=[]
    for b in BONES:
        a,z=ANCHORS[b];A,B=K.REST[b];A=A+([0,0,.055] if b=='head' else [0,0,0]);B=B+([0,0,.055] if b=='head' else [0,0,0]);L,t=transforms_[b]
        errors.extend([np.linalg.norm(L@a+t-A),np.linalg.norm(L@z+t-B)])
    assert max(errors)<1e-8
    edges={tuple(sorted((f[i],f[(i+1)%len(f)]))) for f in D['faces'] for i in range(len(f))}
    pairs=np.array(sorted(edges));s=np.linalg.norm(SRC[pairs[:,0]]-SRC[pairs[:,1]],axis=1);t=np.linalg.norm(q[pairs[:,0]]-q[pairs[:,1]],axis=1)
    valid=s>1e-6;ratio=t[valid]/(.125*s[valid])
    bad=int(np.sum((ratio>3)|(ratio<.2)))
    return {'status':'DATA_AND_REST_ANCHOR_PASS','vertices':len(q),'faces':len(D['faces']),'mapped_bones':len(BONES),'max_anchor_error_m':float(max(errors)), 'edge_ratios_relative_to_uniform_scale':{k:float(v) for k,v in zip(['p01','p50','p99','maximum'],np.percentile(ratio,[1,50,99,100]))},'extreme_edge_count':bad,'measured_edge_count':int(len(ratio)),'limits':'A first rest-space blend candidate only; seam distortions and clothed visual tests remain. No body render or natural movement quality claim.'}
if __name__=='__main__':print(json.dumps(audit(),indent=2))
