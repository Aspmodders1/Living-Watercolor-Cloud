"""Reference-informed, bounded deformation of the original V17 whole portrait.
Not a reconstruction of the reference's character, geometry or artwork.
All controls operate on one premultiplied painting; no pasted facial patches.
"""
import math
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from face_v17 import WholeFace
# brow raise, inner brow raise, eye aperture, mouth corner (positive smile),
# jaw tension, lateral head inclination. Values are normalized artistic controls.
PROFILES={
 'calm':(.05,.04,0,.04,0,0), 'kind':(.22,.1,.08,.30,.04,.08),
 'happy':(.28,.10,-.20,.80,.04,.15), 'excited':(.64,.30,.45,.50,.25,.13),
 'wonder':(.72,.45,.60,.07,.18,.08), 'curious':(.50,.28,.26,.04,.10,.20),
 'worried':(.34,.72,.24,-.35,.45,-.12), 'sad':(.08,.80,-.28,-.62,.30,-.20),
 'emotional':(.25,.67,.12,-.40,.32,-.12), 'fear':(.82,.76,.75,-.45,.75,-.14),
 'suspense':(.35,.54,.34,-.26,.48,-.12),'serious':(-.23,.32,-.14,-.12,.50,.03),
 'anger':(-.55,.35,-.24,-.25,.72,.2),'focused':(-.30,.21,-.18,-.08,.34,.1)}
def smooth(x):x=np.clip(x,0,1);return x*x*(3-2*x)
def envelope(t,duration):
    # Quick onset, slower release, expression stays readable across cuts.
    return float(.45+.55*smooth(t/.27)*smooth((max(.30,duration)-t)/.38))
def gaze(t,direction=0.):
    # Looking at a conversational partner, then one small directed glance.
    # No periodic eye wobble. Modest subpixel texture displacement only.
    return float(np.clip(direction+.24*(smooth((t-.48)/.13)-smooth((t-1.12)/.19)),-1,1))
class PerformanceFace(WholeFace):
    def frame(self,shape,t=0.,emotion='calm',duration=3.,direction=0.,silent=False):
        # Preserve verified Hindi viseme mapping and whole-face morph.
        base=np.asarray(super().frame(shape,t,emotion),np.float32)/255.
        base[:,:,:3]*=base[:,:,3,None]
        y,x=self.yy.copy(),self.xx.copy()
        brow,inner,eye,corner,jaw,tilt=np.asarray(PROFILES.get(emotion,PROFILES['calm']))*envelope(t,duration)
        mx,my=self.info['mouth'];head=smooth((my+65-y)/62)
        # Bounded follow-through, not rubbery stretching. A head tilt pivots
        # at neck and tapers to zero before shoulders; yaw remains 2D.
        theta=.019*tilt*(.65+.35*math.sin(2.8*t))
        dx=x-mx;dy=y-(my+46)
        x+=(dx*math.cos(theta)+dy*math.sin(theta)-dx)*head
        y+=(-dx*math.sin(theta)+dy*math.cos(theta)-dy)*head
        gaze_dir=gaze(t,direction)
        for ex,ey in self.info['eyes']:
            dx=x-ex;dy=y-ey;inner_side=np.sign(mx-ex)
            eg=np.exp(-((dx/13.0)**4+(dy/8.0)**4))
            # Inverse eye opening scales source landmarks continuously.
            y-=dy*eye*.17*eg
            # Small iris-region displacement, not full eyeball rotation.
            x-=1.65*gaze_dir*np.exp(-((dx/5.5)**4+(dy/4.2)**4))
            # Brow raise and separate medial action, no painted-on eyebrows.
            y+=3.4*brow*np.exp(-((dx/17)**2+((dy+11)/4.9)**2))
            y+=2.6*inner*np.exp(-(((dx-inner_side*7)/8.5)**2+((dy+11)/5.5)**2))
        # Smile/frown corners affect cheeks and lip contour but never introduce
        # a new open mouth on a closed phoneme. Smaller during articulation.
        mouth_open=shape[1]*(1-shape[5]);factor=1. if silent or mouth_open<.25 else .45
        for sign in (-1,1):
            cx=mx+sign*15
            k=np.exp(-(((x-cx)/10)**2+((y-my)/7)**2))
            y+=3.3*corner*factor*k
            x-=sign*1.15*corner*factor*k
            cheek=np.exp(-(((x-(mx+sign*24))/14)**2+((y-(my-8))/13)**2))
            y+=1.8*corner*cheek
        y-=1.2*jaw*np.exp(-(((x-mx)/21)**2+((y-(my+18))/9)**2))
        # All images resampled premultiplied; no white halo at alpha boundary.
        dst=np.stack([map_coordinates(base[:,:,k],[y,x],order=1,mode='nearest') for k in range(4)],axis=-1)
        alpha=dst[:,:,3:];rgb=np.divide(dst[:,:,:3],alpha,out=np.zeros_like(dst[:,:,:3]),where=alpha>.003)
        return Image.fromarray(np.uint8(np.clip(np.concatenate([rgb,alpha],2)*255+.5,0,255)),'RGBA')
