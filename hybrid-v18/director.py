"""Deterministic editorial coverage informed by measured reference shot lengths.
Source material is never reused. Camera framing is a 2D subpixel transform.
"""
from dataclasses import dataclass
import math
import numpy as np
from PIL import Image
NARRATOR='__narrator__'
@dataclass(frozen=True)
class Shot:
    start:float
    end:float
    subject:str
    kind:str
    emotion:str
    direction:float
    push:float
    @property
    def duration(self):return self.end-self.start
def coverage(scene,cue,start,end,ordinal):
    # Don't cut away from actual supported cup/walk action.
    speaker=cue['speaker'];cast=scene['cast'];emotion=cue.get('emotion','calm')
    duration=end-start
    if scene.get('action') in ('walk','cup'):
        return [Shot(start,end,'','action',emotion,0,.01)]
    if duration<=0:raise ValueError('nonpositive cue')
    # 1.25–2.35 s typical beat, opening hook more direct; up to 3.2 sec
    # for important quiet reaction/dialogue. Exact cue ends are retained.
    targets=1.75 if ordinal==0 or emotion in ('fear','suspense','excited','anger') else 2.10
    n=max(1,round(duration/targets))
    n=min(n,max(1,int(duration/1.12)))
    edge=np.linspace(start,end,n+1)
    other=[x for x in cast if x!=speaker]
    out=[]
    for j,(a,b) in enumerate(zip(edge,edge[1:])):
        if speaker==NARRATOR:
            if len(cast)>1 and (j+ordinal)%3==1:sub='';kind='wide'
            else:
                sub=cast[(j+ordinal)%len(cast)];kind='reaction' if j%2 else 'medium'
        else:
            if other and j%3==1 and duration>=3.3:
                sub=other[(j//3)%len(other)];kind='reaction'
            else:sub=speaker;kind='medium' if j%2==0 else 'close'
        # Respect conversational screen direction, give listener a different
        # eyeline. No pretend orbit or side-view of a front painting.
        gaze=0. if not sub or len(cast)==1 else (.58 if cast.index(sub)==0 else -.58)
        push=.070 if kind in ('reaction','close') else .035 if kind=='medium' else .025
        out.append(Shot(float(a),float(b),sub,kind,emotion,gaze,push))
    return out
def camera(im,local,shot):
    # Continuous floating-point inverse affine instead of quantized pixel crop.
    w,h=im.size;u=max(0,min(1,local/max(.1,shot.duration)));u=u*u*(3-2*u)
    base={'close':1.17,'reaction':1.08,'medium':1.005,'wide':1.015,'action':1.0}[shot.kind]
    zoom=base+shot.push*u
    if shot.kind=='action':return im
    margin=(1-1/zoom)
    dx=w*margin*(.5+.16*shot.direction*(u-.5))
    dy=h*margin*(.5-.12*u if shot.kind in ('close','reaction') else .5)
    return im.transform((w,h),Image.Transform.AFFINE,(1/zoom,0,dx,0,1/zoom,dy),Image.Resampling.BICUBIC)
