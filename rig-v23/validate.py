"""Validate the realistic head mesh and retargeted facial shapes in Blender."""
import sys, json, os
from pathlib import Path
import bpy
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from portrait import D,VERT,FACES,add_head,add_eyes,add_brows,add_oral,set_expression,armature,pose_rig,K,Speech,speech_act,performance
def run():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    rig=armature('V23 QA');head,keys=add_head(rig);eyes=add_eyes(rig);brows=add_brows(rig);oral=add_oral(rig)
    assert len(VERT)==4350 and len(FACES)==4324 and len(keys)==16
    assert len(set(D["source_ids"]))==len(VERT)
    assert min(min(f) for f in FACES)>=0 and max(max(f) for f in FACES)<len(VERT)
    assert all(abs(sum(g.weight for g in v.groups)-1)<1e-5 for v in head.data.vertices)
    speech=Speech();jaw=[];blink=[];max_displacement=0.;d=speech.seconds+.10
    for t in np.linspace(0,d,61):
        shape,seal,teeth,tongue,phone,vis=speech.frame(t-.06)
        emotion,_=speech_act(t,d);gaze,nuance,b=performance('speech',t,d,speech.blink_centers())
        set_expression(keys,eyes,shape,seal,emotion,gaze,nuance,b,brows,oral,tongue)
        q=K.make_pose(head_yaw=.09*np.sin(t*2.4),head_pitch=.025*np.sin(t*3.))
        pose_rig(rig,*q[:2]);bpy.context.view_layer.update()
        jaw.append(keys['jaw'].value);blink.append(keys['blinkL'].value)
        ev=head.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
        a=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',a);ev.to_mesh_clear()
        assert np.all(np.isfinite(a))
    assert max(jaw)>.3 and max(blink)>.8
    q={'status':'PASS','head_vertices':len(VERT),'head_faces':len(FACES),'expression_shapes':len(keys),'rig_bones':len(rig.data.bones),'evaluated_frames':len(jaw),'peak_jaw_shape':max(jaw),'peak_blink_shape':max(blink),'source_audio_samples':speech.samples,'limitation':'Close-up prototype; licensed facial targets are retargeted to existing verified speech clock, not independently verified phoneme geometry or full-body animation.'}
    print(json.dumps(q,indent=2));Path(sys.argv[sys.argv.index('--')+1]).write_text(json.dumps(q,indent=2))
run()
