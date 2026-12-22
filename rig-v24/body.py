"""V24 dressed donor mesh and localized webbing repair.
The donor surface is never rendered unclothed; clothing is an initial fitted
surface proxy with integrated color regions, not a cloth simulation.
"""
import numpy as np
from retarget import adapt,SRC,D
EDGES=np.array(sorted({tuple(sorted((f[i],f[(i+1)%len(f)]))) for f in D['faces'] for i in range(len(f))}),dtype=int)
N=len(SRC)
NEIGH=[[] for _ in range(N)]
for a,b in EDGES:
    NEIGH[a].append(b);NEIGH[b].append(a)
L=.125*np.linalg.norm(SRC[EDGES[:,1]]-SRC[EDGES[:,0]],axis=1)
def ratios(q):
    return np.linalg.norm(q[EDGES[:,1]]-q[EDGES[:,0]],axis=1)/np.maximum(1e-10,L)
def repaired():
    q,w=adapt();orig=q.copy();before=ratios(q)
    # Repair the web regions locally; never smooth the entire anatomical mesh.
    flagged=set(EDGES[(before>2.7)|(before<.25)].flatten())
    active=set(flagged)
    for _ in range(2):
        active.update(j for i in tuple(active) for j in NEIGH[i])
    mask=np.zeros(N);mask[list(active)]=1.
    for _ in range(55):
        # Simultaneous projection prevents edge ordering bias.
        delta=q[EDGES[:,1]]-q[EDGES[:,0]]
        lens=np.linalg.norm(delta,axis=1)
        target=np.clip(lens,.36*L,2.55*L)
        correction=(lens-target)[:,None]*delta/np.maximum(1e-10,lens[:,None])
        weight=mask[EDGES[:,0]]+mask[EDGES[:,1]]
        use=(weight>0)&(abs(lens-target)>1e-8)
        e=EDGES[use];c=correction[use];ws=weight[use]
        accum=np.zeros_like(q);cnt=np.zeros(N)
        for k,sgn in ((0,1),(1,-1)):
            np.add.at(accum,e[:,k],sgn*c*(mask[e[:,k]]/ws)[:,None]);np.add.at(cnt,e[:,k],mask[e[:,k]])
        q+=.82*accum/np.maximum(1,cnt[:,None])
        q[list(active)]=.994*q[list(active)]+.006*orig[list(active)]
    after=ratios(q)
    return q,w,dict(before_extreme=int(np.sum((before>3)|(before<.2))),after_extreme=int(np.sum((after>3)|(after<.2))),
                    maximum_ratio=float(after.max()),minimum_ratio=float(after.min()),changed_vertices=len(active),
                    max_displacement_mm=float(1000*np.linalg.norm(q-orig,axis=1).max()))
def garment(q,w):
    # Use region weights to identify elbows, wrists and hands rather than
    # arbitrary x thresholds which can color the torso as skin.
    arm=np.array([sum(v for k,v in row.items() if k.startswith(('forearm.','hand.','index.','middle.','ring.','little.','thumb.'))) for row in w])
    upper=np.array([sum(v for k,v in row.items() if k.startswith('upper_arm.')) for row in w])
    hand=np.array([sum(v for k,v in row.items() if k.startswith(('hand.','index.','middle.','ring.','little.','thumb.'))) for row in w])
    # Sleeve extends below elbow, skin only on distal forearm and hands.
    skin=(arm>.65)&((q[:,2]<.99)|(hand>.2))
    pants=(q[:,2]<.94)&((arm+upper)<.25)
    shoe=pants&(q[:,2]<.12)
    labels=np.where(skin,0,np.where(shoe,3,np.where(pants,2,1)))
    # Garment has a soft shell offset; preserve authentic hand thickness.
    # Mild smoothing on covered regions only, no shrinking of exposed skin.
    out=q.copy();covered=labels!=0
    for _ in range(2):
        smooth=np.array([out[js].mean(0) if js else out[i] for i,js in enumerate(NEIGH)])
        out[covered]=.86*out[covered]+.14*smooth[covered]
    # Face labels conservatively clothe mixed boundary faces.
    face_labels=[]
    for f in D['faces']:
        a=labels[list(f)]
        face_labels.append(0 if np.all(a==0) else int(np.bincount(a[a!=0],minlength=4).argmax()))
    return out,face_labels
if __name__=='__main__':
    import json
    q,w,report=repaired();print(json.dumps(report,indent=2))
