"""Blender deformation and geometry QA. Checks actual evaluated mesh,
skeleton endpoints and face shape keys, not just pure-math pose targets."""
import bpy,sys,json,math,os
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import kinematics as K
from demo import character
from rig_mesh import pose_rig
from face_rig import set_face
from speech import Speech
def main():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    rig,f,objs=character('QA')
    skin=[o for o in objs if o.type=='MESH' and any(m.type=='ARMATURE' for m in o.modifiers)]
    checked=0
    for ob in skin:
        for v in ob.data.vertices:
            w=sum(x.weight for x in v.groups)
            assert abs(w-1)<1e-4,(ob.name,v.index,w)
            checked+=1
    fn=f['ob'];assert len(fn.data.vertices)>2400
    basis=np.array([v.co[:] for v in fn.data.vertices])
    poses=[K.locomotion(.48),K.locomotion(.19,True),K.sit(1.8),K.turn(1.1),K.cup(1.85)[:3],K.handshake(1.3)[0][0],K.hug(1.5)[0][0]]
    max_error=0.;n=0
    for p,o,st in poses:
        pose_rig(rig,p,o);bpy.context.view_layer.update()
        for name,(a,b) in p.items():
            actual=np.array(rig.pose.bones[name].head)
            err=np.linalg.norm(a-actual);max_error=max(max_error,err)
            assert err<.0001,(name,err)
            if name.startswith('foot.'):
                toe=np.array(rig.pose.bones[name].tail)
                toe_err=np.linalg.norm(b-toe)
                assert toe_err<.0001,(name,'foot orientation',toe_err)
        dg=bpy.context.evaluated_depsgraph_get()
        for ob in skin:
            ev=ob.evaluated_get(dg);m=ev.to_mesh();vs=np.empty(len(m.vertices)*3,dtype=np.float32)
            m.vertices.foreach_get('co',vs);ev.to_mesh_clear()
            assert np.all(np.isfinite(vs)),ob.name
            n+=1
    # Facial mesh has independent deformation and exact closure key, with
    # 3D eyeballs and physically occluding lids. Evaluate while head rotates.
    set_face(f,(.0,0,0),'calm',0,closure=1,blink=0)
    bpy.context.view_layer.update();assert f['keys']['press'].value==1
    assert f['keys']['jaw'].value==0
    set_face(f,(.9,.3,.0),'fear',.3,gaze=(.005,.002),closure=0,blink=.3,tongue=.3)
    bpy.context.view_layer.update()
    assert f['keys']['jaw'].value>.85 and f['keys']['fear'].value>.7
    dg=bpy.context.evaluated_depsgraph_get();m=fn.evaluated_get(dg).to_mesh();a=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',a);fn.evaluated_get(dg).to_mesh_clear()
    assert np.all(np.isfinite(a)) and len(a)==basis.size
    speech=Speech()
    q={'status':'PASS','bones':len(rig.data.bones),'skinned_mesh_objects':len(skin),'normalized_vertices':checked,'evaluated_meshes':n,'pose_count':len(poses),'max_bone_head_error_m':max_error,'face_vertices':len(fn.data.vertices),'face_shape_keys':list(f['keys']),'verified_hindi_audio_samples':speech.samples,'limitations':['Procedural stylized prototype, not reference-equivalent professional art','No automatic retarget of all V18 painted designs','Finger cylinder constraints are analytic; full mesh collision simulation is not implemented','No cloth or hair dynamics yet']}
    print(json.dumps(q,indent=2))
    if '--' in sys.argv:Path(sys.argv[sys.argv.index('--')+1]).write_text(json.dumps(q,indent=2))
main()

