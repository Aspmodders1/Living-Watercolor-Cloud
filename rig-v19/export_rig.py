"""Build and save an editable original Blender armature and skin meshes."""
import sys,os
if os.environ.get('V19_PYDEPS'):sys.path.insert(0,os.environ['V19_PYDEPS'])
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from demo import character,scene_setup,camera,hide
from face_rig import set_face
from rig_mesh import pose_rig
from kinematics import make_pose
out=Path(sys.argv[sys.argv.index('--')+1]);out.parent.mkdir(parents=True,exist_ok=True)
scene,cam,table,chair,cup=scene_setup(540,960,24);rig,f,objs=character('Anaya')
hide(table+chair+[cup],True);q=make_pose();pose_rig(rig,*q[:2]);set_face(f,(0,0,0),'calm',0,closure=1)
camera(cam,(2.1,-3.8,1.45),(0,0,1.03),46)
bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
bpy.ops.wm.save_as_mainfile(filepath=str(out.resolve()),compress=True)
