"""V24 fitted neckline using the existing V23 anatomical neck.

Only below-jaw geometry is narrowed to meet the garment. No change to
approved facial features or lip/eye expression offsets.
"""
import numpy as np
def fitted_neck(vertices):
    q=np.array(vertices,float,copy=True)
    for i,(x,y,z) in enumerate(q):
        if z>=1.491:continue
        # Lower neck flares into the old V23 shoulder cone: gently fit it
        # inside the real collar rather than adding a second skin cylinder.
        v=np.clip((1.491-z)/.034,0,1);v=v*v*(3-2*v)
        cy=.020
        radius=np.sqrt((x/.066)**2+((y-cy)/.061)**2)
        scale=1-v*(1-1/max(1.,radius))
        q[i,0]=x*scale;q[i,1]=cy+(y-cy)*scale
    return q
