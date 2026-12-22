"""Actual evaluated visible arm panel surface, after subdivision.
Measure all 121 30 FPS sampled grip poses, including right sleeve/forearm
for the table test. Cup profile is the original object's outer silhouette.
"""
import os,sys,json,argparse
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audition import setup
from pose import pose_rig
import grip
from qa_grip import table_hits
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    rig,_,_,_=setup();ob=bpy.data.objects['Exposed arms and trouser panels'];groups={x.index:x.name for x in ob.vertex_groups}
    rnames={i for i,n in groups.items() if n.endswith('.R') and n.startswith(('upper_arm','forearm','hand','index','middle','ring','little','thumb'))}
    hnames={i for i,n in groups.items() if n.endswith('.R') and n.startswith(('hand','index','middle','ring','little','thumb'))}
    out=[]
    for t in np.linspace(0,4,121):
        s=grip.cup(float(t));pose_rig(rig,*s[:2]);bpy.context.view_layer.update();ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());me=ev.to_mesh()
        a=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',a);a=a.reshape(-1,3)
        used=set(i for poly in me.polygons for i in poly.vertices)
        ar=np.array([i for i in used if sum(g.weight for g in me.vertices[i].groups if g.group in rnames)>.5],int)
        hand=np.array([i for i in used if sum(g.weight for g in me.vertices[i].groups if g.group in hnames)>.5],int)
        assert len(hand)>100 and len(ar)>len(hand)
        p=a[hand]-s[3];h=p[:,2];r=np.linalg.norm(p[:,:2],axis=1);d=(r-np.interp(h,[-.065,-.059,.05,.065],[.038,.048,.055,.056]))[abs(h)<.065]
        out.append({'t':float(t),'held':s[4],'hand_vertices':len(hand),'arm_vertices':len(ar),'near_cup_vertices':len(d),
                    'min_radial_mm':float(d.min()*1000) if len(d) else None,'cup_penetration_over_2mm':int(sum(d<-.002)),
                    'arm_table_vertices':table_hits(a,ar,s[3])})
        ev.to_mesh_clear()
    stats={'poses':len(out),'cup_vertex_frames':sum(x['cup_penetration_over_2mm'] for x in out),'arm_table_vertex_frames':sum(x['arm_table_vertices'] for x in out),
           'worst_gap_mm':min(x['min_radial_mm'] for x in out if x['min_radial_mm'] is not None),'frames':out,
           'limits':'Actual evaluated subdivided visible panel vertices; outer radial cup and top AABB only, no mesh triangle or continuous-time physics; separate cuff is not included.'}
    Path(args.out).write_text(json.dumps(stats,indent=2));print({k:v for k,v in stats.items() if k!='frames'},flush=True)
    assert stats['cup_vertex_frames']==0 and stats['arm_table_vertex_frames']==0, 'visible grip regression'
if __name__=='__main__':main()
