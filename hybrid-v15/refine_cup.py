"""V15 cup-only revision. V14 walking and V13 approved expression are inherited."""
import sys, math
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'hybrid-v14'))
import render_v14 as v14
class RoundedSkin(v14.Tube):
    @staticmethod
    def centerline(j):
        a,b,c=v14.vec(j);u=(b-a)/np.linalg.norm(b-a);v=(c-b)/np.linalg.norm(c-b)
        q=min(9.5,np.linalg.norm(b-a)*.42,np.linalg.norm(c-b)*.42)
        p=b-u*q;r=b+v*q;aa=a-u*8;cc=c+v*5
        t=np.linspace(0,1,13)[:,None]
        return np.vstack([aa+(p-aa)*t,(1-t)**2*p+2*(1-t)*t*b+t*t*r,r+(cc-r)*t])[[i for i in range(39) if i not in (13,26)]]
class CupRig(v14.CupRig):
    def __init__(self):
        super().__init__()
        # In V14 the closed grip rotated only -28 degrees at the mouth:
        # the forearm turned much farther than the painted hand. Rotate the
        # whole grip to follow the actual forearm; preserve the wrist radius.
        self.skin=RoundedSkin(self.cell,[(143,112),(155,110),(165,122),(181,133),(190,134),(192,148),(182,151),(167,141),(154,133),(146,122)],[self.arm.a,self.arm.b,self.arm.c],self.factor)
        self.times=[0,.30,.78,.94,1.40,1.80,2.16,2.58,3.15,3.55,3.92,4.35,4.65,4.87,5.30,5.8]
        self.wrists=np.array([[169,137],[175,143],[169,156],[169,156],[178,135],[177,110],[166,94],[151.5,85.5],[151.5,85.5],[166,94],[177,110],[178,135],[169,156],[169,156],[175,143],[169,137]],float)
        self.rotations=np.radians([0,0,0,0,0,-5,-30,-64,-64,-30,-5,0,0,0,0,0])
        self.wc=PchipInterpolator(self.times,self.wrists,axis=0);self.rr=PchipInterpolator(self.times,self.rotations)
    def pose(self,t):
        im,st=super().pose(t)
        a=v14.angle(v14.vec(st['arm_wrist'])-v14.vec(st['arm_elbow']))
        b=self.grip.initial+float(self.rr(np.clip(t,0,5.8)))
        st['wrist_deflection_deg']=abs(math.degrees(math.atan2(math.sin(a-b),math.cos(a-b))))
        return im,st
class Engine(v14.Engine):
    def __init__(self):
        super().__init__();self.cup=CupRig()
