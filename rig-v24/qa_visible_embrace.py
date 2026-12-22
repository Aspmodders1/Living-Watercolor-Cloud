"""Actual evaluated skin/cloth inter-character proximity. Open panel at neck/shoes.
Signed sampled vertices use two-ray confirmation; BVH overlap is a separate
polygon-pair diagnostic, not exact penetration depth or continuous-time physics.
"""
import sys,json,argparse,os
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from interaction_audition import characters,animate
from qa_interaction import inside,summary
import embrace as E

def snapshot(ob,first):
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    a=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',a);a=a.reshape(-1,3)
    faces=[tuple(p.vertices) for p in m.polygons]
    groups={}
    if first:
        g={x.index:x.name for x in ob.vertex_groups}
        hand={k for k,n in g.items() if n.startswith(('hand.','index.','middle.','ring.','little.','thumb.'))}
        arm={k for k,n in g.items() if n.startswith(('forearm.','upper_arm.'))}
        active=set(i for f in faces for i in f)
        fabric=set(i for p in m.polygons if p.material_index in (1,2) for i in p.vertices)
        groups['hand']=np.array([i for i in active if sum(x.weight for x in m.vertices[i].groups if x.group in hand)>.5],int)
        groups['arm']=np.array([i for i in active if sum(x.weight for x in m.vertices[i].groups if x.group in arm)>.5],int)
        groups['fabric']=np.array(sorted(fabric),int)
        groups['all']=np.array(sorted(active),int)
    ev.to_mesh_clear()
    return a,faces,groups

def gaps(a,b,tree,ids):
    d=np.full(len(a),.08,np.float32)
    # Spatial culling cannot remove a vertex within the measured 80 mm band.
    lo=b.min(0)-.08;hi=b.max(0)+.08
    use=ids[np.all((a[ids]>=lo)&(a[ids]<=hi),axis=1)]
    for i in use:
        p=Vector(a[i]);pos,n,_,r=tree.find_nearest(p,.08)
        if pos is not None:d[i]=-r if (p-pos).dot(n)<0 and inside(tree,p) else r
    return d

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--fps',type=float,default=30);p.add_argument('--params',nargs=8,type=float,default=E.DEFAULT);p.add_argument('--verify',action='store_true');args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    pair=characters(True);ids=[];frames=[]
    for n,t in enumerate(np.linspace(0,E.DURATION,round(E.DURATION*args.fps)+1)):
        poses,u=E.pose(float(t),params=args.params);vel=(E.pose(min(t+.02,E.DURATION),params=args.params)[1]-E.pose(max(t-.02,0),params=args.params)[1])/.04
        animate(pair,poses,t,E.DURATION,u,vel);bpy.context.view_layer.update()
        data=[snapshot(q[4]['visible'],n==0) for q in pair]
        if n==0:
            ids=[x[2] for x in data]
            assert min(len(x['hand']) for x in ids)>1000
        trees=[BVHTree.FromPolygons(a.tolist(),f,all_triangles=False) for a,f,_ in data]
        distances=[gaps(data[k][0],data[1-k][0],trees[1-k],ids[k]['all']) for k in (0,1)]
        m={g:summary([d[ix[g]] for d,ix in zip(distances,ids)]) for g in ids[0]}
        ov=len(trees[0].overlap(trees[1]))
        frames.append({'t':float(t),'progress':u,**m,'overlap_face_pairs':ov,'hand_near_each':[summary([d[ix['hand']]])['near_contact_vertices'] for d,ix in zip(distances,ids)]})
        if n%max(1,round(args.fps/3))==0:print(n,round(u,3),[(g,m[g]['penetrations_over_2mm'],m[g]['near_contact_vertices']) for g in ('hand','arm','fabric','all')],ov,flush=True)
    out={'poses':len(frames),'metrics':{g:{'vertex_frames_over_2mm':sum(x[g]['penetrations_over_2mm'] for x in frames),'worst_gap_mm':min(x[g]['minimum_gap_mm'] for x in frames),'held_min_near_vertices':min(x[g]['near_contact_vertices'] for x in frames if x['progress']>.999),'vertices_per_pose':sum(len(ix[g]) for ix in ids)} for g in ids[0]},'total_overlap_face_pairs':sum(x['overlap_face_pairs'] for x in frames),'held_min_near_each':[min(x['hand_near_each'][i] for x in frames if x['progress']>.999) for i in (0,1)],'frames':frames,'limits':'Skin and continuous fitted shirt/trousers visible panels only, actual deformed subdivided mesh; excludes head, collar and shoes. Groups overlap. Signed point samples are not exact penetration depth; BVH overlap identifies intersecting surface candidates.'}
    Path(args.out).write_text(json.dumps(out,indent=2));print({k:v for k,v in out.items() if k!='frames'},flush=True)
    if args.verify:
        assert out['poses']==145 and out['metrics']['all']['vertex_frames_over_2mm']==0
        assert out['total_overlap_face_pairs']==0 and min(out['held_min_near_each'])>=20
if __name__=='__main__':main()
