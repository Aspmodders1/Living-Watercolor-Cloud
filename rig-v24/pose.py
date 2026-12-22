"""Yaw-aware hierarchical bone roll for V24 dense skin weights."""
import numpy as np
from mathutils import Vector,Matrix
from kinematics import REST,REST_ORIENT,parent_map
def pose_rig(rig,pose,orient):
    mats={};rotations={}
    for name,parent in parent_map().items():
        bone=rig.data.bones[name];a,b=pose[name];r0,r1=REST[name]
        if name in orient:
            rotation=Matrix(orient[name]@REST_ORIENT[name].T).to_3x3()
        else:
            # Carry parent roll before solving the new axis; global shortest
            # rotation flips badly near 180-degree body turns.
            carry=rotations[parent] if parent else Matrix.Identity(3)
            ref=carry@Vector(r1-r0)
            rotation=ref.rotation_difference(Vector(b-a)).to_matrix()@carry
        rotations[name]=rotation
        desired=(rotation@bone.matrix_local.to_3x3()).to_4x4();desired.translation=Vector(a)
        args={}
        if parent:args={'parent_matrix':mats[parent],'parent_matrix_local':rig.data.bones[parent].matrix_local}
        rig.pose.bones[name].matrix_basis=bone.convert_local_to_pose(desired,bone.matrix_local,invert=True,**args)
        mats[name]=desired
    return mats
