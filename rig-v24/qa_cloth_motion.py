"""Verify the procedural fabric morphs move cloth, not exposed skin.
Test actual posed evaluated mesh difference with morphs enabled/disabled.
"""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qa_visible_embrace import *
import frontal_hug as F
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--action',choices=['embrace','frontal_hug'],default='embrace');a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    module=F if a.action=='frontal_hug' else E
    pair=characters(True);key_report=[];frames=[]
    for ch in pair:
        ob=ch[4]['visible'];keys=ch[4]['cloth_keys'];basis=ob.data.shape_keys.key_blocks[0]
        b=np.array([tuple(v.co) for v in basis.data]);fabric=set(i for f in ob.data.polygons if f.material_index==1 for i in f.vertices)
        skin=set(i for f in ob.data.polygons if f.material_index==0 for i in f.vertices)
        for name,key in keys.items():
            d=np.linalg.norm(np.array([tuple(v.co) for v in key.data])-b,axis=1)
            used=set(np.flatnonzero(d>1e-7))
            assert used and used<=fabric and not used&skin
            key_report.append({'character':ch[0].name,'key':name,'moved_vertices':len(used),'maximum_mm':float(d.max()*1000),'skin_moved_vertices':len(used&skin)})
    for t in (np.array([.4,.9,1.3,2.4,3.6,4.4])*module.DURATION/E.DURATION):
        st,p=module.pose(float(t));v=(module.pose(min(t+.02,module.DURATION))[1]-module.pose(max(t-.02,0))[1])/.04
        animate(pair,st,t,module.DURATION,p,v);bpy.context.view_layer.update()
        for ch in pair:
            ob=ch[4]['visible'];keys=ch[4]['cloth_keys']
            values={n:k.value for n,k in keys.items()};on,faces,_=snapshot(ob,False)
            for k in keys.values():k.value=0
            bpy.context.view_layer.update();off,_,_=snapshot(ob,False)
            for n,k in keys.items():k.value=values[n]
            delta=np.linalg.norm(on-off,axis=1);frames.append({'t':t,'character':ch[0].name,'shape_values':values,'max_evaluated_displacement_mm':float(delta.max()*1000),'changed_evaluated_vertices':int(sum(delta>1e-6))})
    out={'action':a.action,'keys':key_report,'poses':frames,'limits':'Pose-driven shape key fold response, not a cloth simulation. Skin displacement check is on raw key vertices; evaluated moves include subdivision.'}
    Path(a.out).write_text(json.dumps(out,indent=2));print(out,flush=True)
    assert max(x['max_evaluated_displacement_mm'] for x in frames)>1 and all(x['skin_moved_vertices']==0 for x in key_report)
if __name__=='__main__':main()
