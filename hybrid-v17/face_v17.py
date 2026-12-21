"""A full painted facial-performance rig.

All pose sources are complete, separately painted portraits. Every frame is
a shared geometry morph of whole RGBA paintings, never a mouth layer pasted
onto a still. Blink/concern/breath deform the same geometry.
"""
from pathlib import Path
import json,math
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
ROOT=Path(__file__).resolve().parent
def smooth(x):
    x=np.clip(x,0,1);return x*x*(3-2*x)
def weights(shape):
    width,opening,roundness,teeth,tongue,closure=shape
    op=opening*(1-closure)
    if op<.18:return np.array([1,0,0,0],np.float32)
    q=float(smooth(roundness));e=float(smooth(min(1,teeth*1.25))*(1-q));a=max(0,1-q-e)
    # Aperture differs by vowel family. Use the painted OO and EE poses at
    # their natural openings, rather than squeezing a foreign mouth image.
    opening_ref=8*a+3.3*q+3.4*e
    amount=float(np.clip(op/max(1.,opening_ref),0,1))
    return np.array([1-amount,amount*a,amount*q,amount*e],np.float32)
def blink_curve(t):
    # A single spontaneous blink in the first inter-question beat; later
    # blinks spaced irregularly to avoid a repetitive robotic cadence.
    b=0.
    for center in (.99,4.59,8.95,12.70,17.20,21.62,25.73,29.48):
        start=center-.065;end=center+.10
        if start<=t<=center:b=max(b,float(smooth((t-start)/(center-start))))
        elif center<t<=end:b=max(b,float(smooth((end-t)/(end-center))))
    return b
class WholeFace:
    def __init__(self,key):
        self.key=key;self.info=json.loads((ROOT/'assets/catalog.json').read_text())[key]
        self.poses=[Image.open(ROOT/f'assets/{key}-{i}.webp').convert('RGBA') for i in range(4)]
        self.base=self.poses[0];self.w,self.h=self.base.size
        self.lips=np.asarray(self.info["lips"],np.float32)
        self.yy,self.xx=np.mgrid[:self.h,:self.w].astype(np.float32)
        self.images=[]
        for pose in self.poses:
            a=np.array(pose,np.float32)/255.
            a[:,:,:3]*=a[:,:,3,None];self.images.append(a)
        raw=np.load(ROOT/f'assets/{key}-flow.npz')['flow']
        if raw.dtype==np.int8:grid=raw.astype(np.float32)/6;stride=4
        else:grid=raw.astype(np.float32);stride=2
        self.flow=np.array([[map_coordinates(f,[self.yy/stride,self.xx/stride],order=1,mode='nearest') for f in v] for v in grid],np.float32)
    def warp(self,shape,t=0.,emotion='calm'):
        ww=weights(shape);target=np.einsum('i,ijkm->jkm',ww,self.flow,optimize=False)
        # Full neutral-to-performance correspondence. Every painted contour,
        # not just the lips, moves to the same shared geometry.
        qy=self.yy.copy();qx=self.xx.copy()
        blink=(.48 if self.key=='young_woman' else .28)*blink_curve(t)
        concern={'worried':1.,'fear':1.,'sad':.55,'serious':.45,'curious':.35,'happy':-.28}.get(emotion,0.)
        # A genuine articulated head pivot relative to neck and shoulders,
        # plus phrase-level emphasis rather than rotating the entire portrait.
        mx,my=self.info['mouth'];pivot=my+47
        head=smooth((pivot+13-qy)/44)
        emphasis=(.55+.45*math.sin(t*3.4-.7))*max(0.,shape[1]*(1-shape[5]))/8
        angle=math.radians((.9+concern*.7)*math.sin(t*2.1+.3)+.65*emphasis)
        dx=qx-mx;dy=qy-pivot
        nx=dx*math.cos(angle)+dy*math.sin(angle)+mx
        ny=-dx*math.sin(angle)+dy*math.cos(angle)+pivot
        qx+=(nx-qx+1.3*math.sin(t*1.7))*head
        qy+=(ny-qy+1.15*emphasis)*head
        # Inverse eyelid compression and upper-face expression, as deformation
        # of original eye paint. No drawn eye, black line or mouth overlay.
        for ex,ey in self.info['eyes']:
            dx=qx-ex;dy=qy-ey
            # Actual upper/lower eyelids converge slightly below the open
            # aperture centre; outside the eye the source geometry is fixed.
            half=7.3 if self.key not in ('grandmother','grandfather') else 6.2
            dst=max(.40,half*(1-blink*.95));mid=1.7*blink
            source=np.interp(dy,[-9.7,mid-dst,mid+dst,12.],[-9.7,-half,half,12.])
            g=smooth((17-np.abs(dx))/6.5)
            qy+=np.where((dy>-9.7)&(dy<12.),source-dy,0.)*g
            brow=concern*(1.0+1.0*math.sin(t*3.1+.3)+.45*emphasis)
            qy+=brow*np.exp(-((qx-ex)/15)**2-((qy-(ey-11))/5.5)**2)
        # Small neck/shoulder breathing and face tilt are also applied in this
        # same coordinate system, not an independent cutout head.
        neck=np.clip((qy-self.h*.55)/(self.h*.45),0,1)
        qy-=.7*math.sin(t*2.0)*neck*(1-neck)*4
        # Use the shared relative displacement of each complete painting.
        # At any exact pose the deformation is identically zero. A bounded,
        # smooth inverse approximation avoids folding around narrow lip gaps.
        prem=np.zeros((self.h,self.w,4),np.float32)
        # Use the geometry-weighted real mouth aperture as an analytic
        # constraint on each WHOLE pose warp. Texture weights are sharpened
        # globally so a closed lip never ghosts through an open aperture.
        dest=ww@self.lips;cx,cy,dw,dh=dest
        dh=max(1.5,dh)
        radial=np.sqrt(((qx-cx)/48)**2+((qy-cy)/35)**2)
        lipgeom=smooth((1-radial)/.38)
        tw=ww**2.6;tw/=tw.sum()
        for i,w in enumerate(tw):
            if w<.001:continue
            delta=self.flow[i]-target
            sy=qy+map_coordinates(delta[0],[qy,qx],order=1,mode='nearest')
            sx=qx+map_coordinates(delta[1],[qy,qx],order=1,mode='nearest')
            mx,my,sw,sh=self.lips[i]
            lx=np.interp(qx,[cx-52,cx-dw/2,cx+dw/2,cx+52],[mx-52,mx-sw/2,mx+sw/2,mx+52])
            ly=np.interp(qy,[cy-38,cy-dh/2,cy+dh/2,cy+38],[my-38,my-max(1.5,sh)/2,my+max(1.5,sh)/2,my+38])
            sx=sx*(1-lipgeom)+lx*lipgeom;sy=sy*(1-lipgeom)+ly*lipgeom
            for c in range(4):
                prem[:,:,c]+=w*map_coordinates(self.images[i][:,:,c],[sy,sx],order=1,mode='nearest')
        # Premultiplied throughout; no colored backdrop seams at the jaw.
        a=prem[:,:,3];rgb=np.divide(prem[:,:,:3],a[:,:,None],out=np.zeros_like(prem[:,:,:3]),where=a[:,:,None]>.003)
        return Image.fromarray(np.uint8(np.clip(np.dstack([rgb,a])*255+.5,0,255)),'RGBA')
    def frame(self,shape,t=0.,emotion='calm'):return self.warp(shape,t,emotion)
