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
    cinema='--cinema-v22' in sys.argv
    art='--art-v21' in sys.argv or cinema
    rig,f,objs=character('QA',art=art,cinema=cinema)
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
    art_checks={}
    if art:
        from art_v21 import scalp_point,apply_secondary
        from face_rig import surface
        from acting_v21 import speech_act
        first=f['hair_cap'];assert len(first.data.vertices)==96*31
        # Coverage margin from corresponding original scalp surface.
        minimum=10.
        for i in range(31):
            u=i/30
            for j in range(96):
                angle=2*math.pi*j/96;c=math.cos(angle);part=math.atan2(math.sin(angle-.25),math.cos(angle-.25))
                edge=.043+.095*max(0,c)**1.2-.145*max(0,-c)**1.2+.026*math.exp(-(part/.50)**2)*max(0,c)
                z=.213+u*(edge-.213)
                q0=surface(angle,z);q1=scalp_point(angle,u)
                margin=np.dot(q1-q0,[math.sin(angle),-math.cos(angle),0.])
                minimum=min(minimum,margin)
        assert minimum>.004
        assert len(f['cloth_secondary'])==3 and len(f['hair_secondary'])==2
        apply_secondary(f,'walk',.25)
        assert any(abs(k.value)>.01 for k in f['cloth_secondary'])
        assert any(abs(k.value)>.01 for k in f['hair_secondary'])
        # The independent acting envelope must not alter verified phoneme controls.
        for t in np.linspace(0.,speech.seconds,120):
            shape,seal,teeth,tongue,phone,viseme=speech.frame(float(t))
            set_face(f,shape,'worried',t,closure=seal,teeth=teeth,tongue=tongue)
            old=[f['keys'][x].value for x in ('jaw','round','wide','press')]
            emotion,gaze=speech_act(float(t),speech.seconds)
            set_face(f,shape,emotion,t,gaze,closure=seal,teeth=teeth,tongue=tongue)
            new=[f['keys'][x].value for x in ('jaw','round','wide','press')]
            assert np.allclose(old,new,atol=1e-7)
        art_checks={'scalp_vertices':len(first.data.vertices),'minimum_radial_scalp_margin_m':minimum,'cloth_secondary_keys':len(f['cloth_secondary']),'hair_secondary_keys':len(f['hair_secondary']),'phoneme_control_samples_unchanged':120}
    cinema_checks={}
    if cinema:
        from acting_v22 import performance
        from profile_v22 import profile_points,eye_patch_points,unprofile_points
        # All rigid head anatomy and every keyed rest shape share the profile.
        parts=f['mapped_head_parts'];assert len(parts)>35
        assert {'inner_brow','brow_asym'}<=set(f['keys'])
        head=f['ob'];base=head.data.shape_keys.key_blocks['Basis']
        bz=[p.co.z for p in base.data]
        neck=bpy.data.objects['QA neck']
        overlap=max(p.co.z for p in neck.data.vertices)-min(bz)
        assert overlap>.025,(overlap,min(bz))
        assert .34<max(bz)-min(bz)<.39
        # Evaluate eyelid vertices in rest coordinates (not a texture or a
        # shape-key scalar alone). The aperture should close for both eyes.
        lid_spans=[]
        delta=head.data.shape_keys.key_blocks['blink']
        for side in (-1,1):
            indices=[i for i,s in f['lid_indices'] if s==side]
            neutral=np.ptp([base.data[i].co.z for i in indices])
            closed=np.ptp([delta.data[i].co.z for i in indices])
            assert neutral>.015 and closed<neutral*.04,(side,neutral,closed)
            lid_spans.append({'side':side,'neutral_m':float(neutral),'closed_m':float(closed)})
        # Neutral and all performance gaze/brow channels preserve speech.
        max_gaze_error=0.
        from acting_v21 import speech_act
        for t in np.linspace(0.,speech.seconds,120):
            shape,seal,teeth,tongue,phone,viseme=speech.frame(float(t))
            emo,_=speech_act(float(t),speech.seconds)
            set_face(f,shape,emo,t,closure=seal,teeth=teeth,tongue=tongue)
            old=[f['keys'][x].value for x in ('jaw','round','wide','press')]
            gaze,nuance,blink=performance('speech',float(t),speech.seconds,speech.blink_centers())
            set_face(f,shape,emo,t,gaze,blink=blink,closure=seal,teeth=teeth,tongue=tongue,nuance=nuance)
            assert np.allclose(old,[f['keys'][x].value for x in ('jaw','round','wide','press')],atol=1e-7)
            gx,gz=gaze;yoff=.024*((gx/.041)**2+(gz/.027)**2)
            for ec,iris,pupil,iv,pv in f['eyes']:
                actual=np.array([v.co[:] for v in iris.data.vertices])
                expected=profile_points(eye_patch_points(iv,ec,(gx,gz),.00055))
                max_gaze_error=max(max_gaze_error,float(np.max(np.abs(actual-expected))))
        assert max_gaze_error<1e-6
        # Measure actual closed keyed skin in original eye space, not just
        # aperture width or a hardcoded comparison. Every ring vertex inside
        # the globe projection must remain in front of the sclera.
        clearances=[]
        for i,ec in f['eye_ring_indices']:
            x,y,z=unprofile_points(delta.data[i].co[:])
            inside=1-((x-ec[0])/.036)**2-((z-ec[2])/.024)**2
            if inside>0:clearances.append(float(ec[1]-.031*math.sqrt(inside)-y))
        min_clearance=min(clearances)
        assert min_clearance>.0053,(min_clearance,len(clearances))
        blink_centers=speech.blink_centers()
        for center in blink_centers:
            assert any(a+.06<=center-.055 and center+.09<=b+.06 for a,b in speech.blink_windows)
        cinema_checks={'mapped_head_parts':len(parts),'head_height_m':max(bz)-min(bz),'neck_head_overlap_m':overlap,'lid_apertures':lid_spans,'gaze_mesh_max_error_m':max_gaze_error,'closed_lid_min_sclera_clearance_m':min_clearance,'tested_lid_contact_vertices':len(clearances),'aligned_silent_blink_centers_seconds':blink_centers,'phoneme_control_samples_unchanged':120}
    q={'status':'PASS','art_v21':art,'cinema_v22':cinema,'cinema_checks':cinema_checks,'art_checks':art_checks,'bones':len(rig.data.bones),'skinned_mesh_objects':len(skin),'normalized_vertices':checked,'evaluated_meshes':n,'pose_count':len(poses),'max_bone_head_error_m':max_error,'face_vertices':len(fn.data.vertices),'face_shape_keys':list(f['keys']),'verified_hindi_audio_samples':speech.samples,'limitations':['Procedural stylized prototype, not reference-equivalent professional art','No automatic retarget of all V18 painted designs','Finger cylinder constraints are analytic; full mesh collision simulation is not implemented','V21 has bounded procedural secondary motion, not physical cloth/hair simulation' if art else 'No cloth or hair dynamics yet']}
    print(json.dumps(q,indent=2))
    if '--' in sys.argv:Path(sys.argv[sys.argv.index('--')+1]).write_text(json.dumps(q,indent=2))
main()

