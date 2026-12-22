"""Evaluate actual subdivided visible hand panels against opposed full donor.
Vertex-to-surface parity report at 30 FPS; no full physical certification.
"""
import os,sys,json,argparse
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from interaction_audition import characters
from qa_interaction import distance,summary
from pose import pose_rig
import interaction as I
def snapshot(obj,topology=False,select=False):
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());me=ev.to_mesh()
    a=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',a);a=a.reshape(-1,3)
    faces=[tuple(p.vertices) for p in me.polygons] if topology else None
    ids=None
    if select:
        names={g.index:g.name for g in obj.vertex_groups}
        right={i for i,n in names.items() if n.endswith('.R') and n.startswith(('hand.','index.','middle.','ring.','little.','thumb.'))}
        active=set(i for p in me.polygons if p.material_index==0 for i in p.vertices)
        ids=np.array([i for i in active if sum(g.weight for g in me.vertices[i].groups if g.group in right)>.5],int)
    ev.to_mesh_clear()
    return a,faces,ids
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    pair=characters();faces=[];ids=[];frames=[]
    for n,t in enumerate(np.linspace(0,2.6,79)):
        states=I.handshake(float(t))[0]
        for data,s in zip(pair,states):pose_rig(data[0],*s[:2])
        bpy.context.view_layer.update();visible=[];donor=[]
        for i,data in enumerate(pair):
            a,_,ix=snapshot(data[4]['visible'],select=n==0);visible.append(a)
            b,f,_=snapshot(data[1],topology=n==0);donor.append(b)
            if n==0:ids.append(ix);faces.append(f);assert len(ix)>1000
        d=[distance(visible[0],donor[1],ids[0],faces[1]),distance(visible[1],donor[0],ids[1],faces[0])]
        frames.append({'t':float(t),**summary(d)})
    out={'poses':len(frames),'sampled_visible_hand_vertices':sum(map(len,ids)),'penetration_vertex_frames':sum(x['penetrations_over_2mm'] for x in frames),'worst_gap_mm':min(x['minimum_gap_mm'] for x in frames),'held_min_contact_vertices':min(x['near_contact_vertices'] for x in frames if .8<x['t']<1.8),'frames':frames,'limits':'Actual visible subdivided hand skin vertices versus opposing subdivided donor surface, not the entire rendered character or full solid collision. Near contacts are signed distance [-2,4]mm.'}
    Path(args.out).write_text(json.dumps(out,indent=2));print({k:v for k,v in out.items() if k!='frames'},flush=True)
    assert out['penetration_vertex_frames']==0 and out['held_min_contact_vertices']>20
if __name__=='__main__':main()
