"""Pose-level bidirectional mesh proximity audit (Blender).
Signed nearest-face distances with two-ray parity confirmation are a
vertex-surface proxy, not solid collision physics; donor neck is open.
"""
import os,sys,json,argparse
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'rig-v19')]
import kinematics as K
import interaction as I
from body import repaired,garment
from retarget import D
from rig_mesh import armature,mesh,bind,material
from pose import pose_rig
from calibrate_grip import points
def scene():
    q,w,_=repaired();q,_=garment(q,w)
    out=[]
    for n in ('A','B'):
        rig=armature('QA '+n);ob=mesh('QA donor '+n,q,D['faces'],[material('QA'+n,(.3,.2,.1))]);bind(ob,rig,w);out.append((rig,ob))
    ids=np.array([i for i,row in enumerate(w) if sum(v for k,v in row.items() if k.endswith('.R') and k.startswith(('hand.','index.','middle.','ring.','little.','thumb.')))>.5],int)
    face_ids=D['faces']
    return out,ids,face_ids
def inside(tree,p):
    # Horizontal rays avoid the donor's open neck. Require both parity
    # directions to agree so edge/cap ambiguity is not called collision.
    outcomes=[]
    for direction in (Vector((.934,.353,.011)),Vector((-.61,.79,.017))):
        direction.normalize();origin=Vector(p);count=0
        for _ in range(32):
            hit,_,_,_=tree.ray_cast(origin,direction,3.)
            if hit is None:break
            count+=1;origin=hit+direction*.00007
        outcomes.append(count%2==1)
    return all(outcomes)
def distance(a,b,ids,faces):
    # Full donor surface avoids spurious negative nearest distances at
    # an artificial cut wrist. Sign is cross-checked with ray parity.
    tree=BVHTree.FromPolygons(b.tolist(),faces,all_triangles=False)
    d=[]
    for p in a[ids]:
        pos,normal,idx,dist=tree.find_nearest(Vector(p),.08)
        if pos is None:d.append(.08);continue
        val=(Vector(p)-pos).dot(normal)
        d.append(-dist if val<0 and inside(tree,p) else dist)
    return np.array(d)
def evaluate(pair,ids,faces,poses):
    for (rig,ob),s in zip(pair,poses):pose_rig(rig,*s[:2])
    a,b=[points(ob) for rig,ob in pair]
    return distance(a,b,ids,faces),distance(b,a,ids,faces)
def summary(d):
    x=np.concatenate(d)
    return {'penetrations_over_2mm':int(sum(x<-.002)),'minimum_gap_mm':float(x.min()*1000),'near_contact_vertices':int(sum((x>=-.002)&(x<=.004))), 'sampled_vertices':len(x)}
def objective(d):
    x=np.concatenate(d)*1000
    pen=np.maximum(-x-1.3,0.)
    near=np.sort(np.abs(x))[:30]
    return float(np.sum(pen**2)*.12+np.max(pen)**2*3+np.mean(np.maximum(near-2.5,0)**2)*4+max(0,20-sum((x>=-2)&(x<=4)))**2*.10)
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--calibrate',action='store_true');args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    pair,ids,faces=scene();print('mesh hand vertices',len(ids),'faces',len(faces),flush=True)
    base=evaluate(pair,ids,faces,K.handshake(1.3)[0]);print('BASE',summary(base),objective(base),flush=True)
    params=np.array(I.DEFAULT,float);history=[]
    def trial(params):return evaluate(pair,ids,faces,I.handshake(1.3,params=params)[0])
    best=objective(trial(params))
    if args.calibrate:
        # deterministic coordinate descent on both actual evaluated hand meshes.
        for multiplier in (.5,.25,.125):
            step=np.array([.010,.009,.12,.12,.12,.09])*multiplier
            for cycle in range(3):
                changed=False
                for i in range(len(params)):
                    for s in (-1,1):
                        x=params.copy();x[i]+=s*step[i]
                        lo=[.055,-.06,.05,-.45,-.65,-.35];hi=[.19,.06,.98,.45,.65,.35]
                        if not lo[i]<=x[i]<=hi[i]:continue
                        value=objective(trial(x))
                        if value+1e-7<best:params=x;best=value;changed=True
                if not changed:break
            history.append({'params':params.tolist(),'objective':best});print(history[-1],flush=True)
    result={'baseline_hold':summary(base),'calibrated_hold':summary(trial(params)),'params':params.tolist(),'objective':best,'history':history}
    print('FINAL',result,flush=True)
    frames=[]
    for t in np.linspace(0,2.6,79):
        old=evaluate(pair,ids,faces,K.handshake(float(t))[0]);new=evaluate(pair,ids,faces,I.handshake(float(t),params=params)[0])
        frames.append({'t':float(t),'before':summary(old),'after':summary(new)})
    result['frames']=frames
    result['limits']='Sampled donor hand vertices to full opposing donor surface; negative nearest distances cross-checked using two horizontal ray parities; surface is open at neck. Contact means vertices within [-2,4]mm. Not exact triangle/continuous collision.'
    Path(args.out).write_text(json.dumps(result,indent=2))
    if not args.calibrate:
        assert sum(x['after']['penetrations_over_2mm'] for x in frames)==0
        assert min(x['after']['near_contact_vertices'] for x in frames if .8<x['t']<1.8)>20
if __name__=='__main__':main()
