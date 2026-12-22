"""Original character proportions; one coherent transform for every head part.
All transformations operate in rest space; skeleton and animation unchanged."""
import numpy as np
HEAD_Z=1.55
HEAD_SCALE_Z=.88
HEAD_DROP=.024

def profile_points(points):
    a=np.asarray(points,dtype=float)
    out=a.copy()
    z=a[...,2]
    # Soften lower cheek volume, preserve rounded forehead, shorten cranium.
    cheek=np.exp(-((z-1.65)/.077)**2)
    out[...,0]=a[...,0]*(.90-.055*cheek)
    out[...,1]=a[...,1]*.94
    out[...,2]=HEAD_Z+(z-HEAD_Z)*HEAD_SCALE_Z-HEAD_DROP
    return out

def neck_points(points):
    a=np.asarray(points,dtype=float);out=a.copy()
    u=np.clip((a[...,2]-1.455)/.115,0.,1.)
    u=u*u*(3-2*u)
    out[...,0]*=1-.17*u
    out[...,1]*=1-.11*u
    out[...,1]+=.009*u
    return out

def eye_patch_points(points,center,gaze=(0.,0.),offset=.0006):
    """Conform iris/pupil to the true sclera ellipsoid with sub-mm clearance.
    Unlike translated flattened balls, gaze does not protrude through lids."""
    co=np.asarray(points,dtype=float).copy();ec=np.asarray(center,dtype=float)
    co[...,0]+=gaze[0];co[...,2]+=gaze[1]
    dx=(co[...,0]-ec[0])/.036;dz=(co[...,2]-ec[2])/.024
    co[...,1]=ec[1]-.031*np.sqrt(np.maximum(.006,1-dx*dx-dz*dz))-offset
    return co


def unprofile_points(points):
    a=np.asarray(points,dtype=float);out=a.copy()
    z=HEAD_Z+(a[...,2]-HEAD_Z+HEAD_DROP)/HEAD_SCALE_Z
    out[...,2]=z
    out[...,0]=a[...,0]/(.90-.055*np.exp(-((z-1.65)/.077)**2))
    out[...,1]=a[...,1]/.94
    return out
