"""Measure actual evaluated donor hand radial gaps relative to the cup profile."""
import sys,json,argparse,os
from pathlib import Path
import bpy
if os.environ.get("V19_PYDEPS"):sys.path.insert(0,os.environ["V19_PYDEPS"])
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'rig-v19')]
from rig_mesh import armature,mesh,bind,material
from body import repaired,garment
from retarget import D
from pose import pose_rig
import grip
import kinematics as K
GROUPS=('hand.','index.','middle.','ring.','little.','thumb.')
LEGACY=(-.113,.012,-.005,.069,.069,.069,.069,.070)
def scene():
    q,w,_=repaired();q,_=garment(q,w)
    rig=armature('Evaluation skeleton')
    ob=mesh('Evaluated donor hand proxy',q,D['faces'],[material('QA',(.3,.2,.1))]);bind(ob,rig,w)
    ids={name:np.array([i for i,row in enumerate(w) if sum(v for k,v in row.items() if k.endswith('.R') and k.startswith(name))>.5],int) for name in GROUPS}
    return rig,ob,ids
def points(ob):
    bpy.context.view_layer.update();ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    arr=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',arr);ev.to_mesh_clear();return arr.reshape(-1,3)
def gaps(arr,c,ids):
    out={}
    for name,ix in ids.items():
        p=arr[ix]-c;h=p[:,2];r=np.linalg.norm(p[:,:2],axis=1)
        rmax=np.interp(h,[-.065,-.059,.05,.065],[.038,.048,.055,.056])
        d=(r-rmax)[abs(h)<.065]
        out[name]=d
    return out
def summary(d):
    return {k:dict(samples=len(x),minimum_gap_mm=round(float(x.min()*1000),4) if len(x) else None,
                   penetration_over_2mm=int(sum(x<-.002)),close_contact=int(sum(abs(x)<.004))) for k,x in d.items()}
def score(d):
    # Positive radial gaps are clearance; negative outer-cylinder gaps are
    # candidate penetration. Penalize deep intersections more heavily than
    # excess clearance, but retain an actual multi-finger contact region.
    acc=0.
    for name,x in d.items():
        if not len(x):acc+=100;continue
        mm=x*1000
        acc+=float(np.sum(np.maximum(-mm-1.2,0)**2))*.12
        acc+=float(max(0.,-mm.min()-1.5)**2)*2
        c=np.sort(np.abs(mm))[:min(8,len(mm))]
        acc+=float(np.mean(np.maximum(c-3,0)**2))*(.8 if name=='little.' else 2.0)
    return acc
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    rig,ob,ids=scene()
    def evaluate(params,t=1.85,baseline=False):
        state=K.cup(t) if baseline else grip.cup(t,params=params)
        pose_rig(rig,*state[:2]);return gaps(points(ob),state[3],ids)
    base=evaluate(grip.DEFAULT,baseline=True);print('baseline',score(base),summary(base),flush=True)
    params=np.array(LEGACY,float);best=score(evaluate(params));history=[]
    # Deterministic coordinate descent; no API or external optimizer.
    for step in [.006,.003,.0015,.00075]:
        for cycle in range(3):
            changed=False
            for i in range(len(params)):
                for sign in (-1,1):
                    trial=params.copy();trial[i]+=step*sign
                    if i==0 and not -.15<=trial[i]<=-.095:continue
                    if i==1 and not -.016<=trial[i]<=.046:continue
                    if i==2 and not -.024<=trial[i]<=.025:continue
                    if i>=3 and not .055<=trial[i]<=.092:continue
                    value=score(evaluate(trial))
                    if value+1e-7<best:
                        params=trial;best=value;changed=True
            if not changed:break
        history.append({'step_m':step,'score':best,'params':params.tolist()});print(history[-1],flush=True)
    d=evaluate(params);checks=[]
    for t in np.linspace(0,4,121):
        a=evaluate(params,float(t),True);b=evaluate(params,float(t))
        checks.append(dict(t=float(t),before=summary(a),after=summary(b)))
    result={'baseline':summary(base),'calibrated':summary(d),'parameters':params.tolist(),'baseline_score':score(base),'calibrated_score':score(d),'history':history,'frames':checks,'limits':'Radial clearance of pre-subdivision evaluated donor proxy vertices relative to the cup outer profile. Not full triangle/object collision certification; near cap and inside hollow cup require additional checks.'}
    Path(args.out).write_text(json.dumps(result,indent=2));print('FINAL',best,summary(d),flush=True)
if __name__=='__main__':main()
