"""Selective, exposure-safe cinematic color; original art, no copied LUT."""
import numpy as np
from PIL import Image
from functools import lru_cache
@lru_cache(maxsize=8)
def fields(w,h):
    yy,xx=np.mgrid[0:h,0:w].astype(np.float32)
    x=xx/w;y=yy/h
    key=np.exp(-((x-.35)/.50)**2-((y-.39)/.55)**2)
    rim=np.exp(-((x-.91)/.35)**2-((y-.27)/.66)**2)
    vignette=np.clip(1-.24*((x-.5)/.69)**2-.14*((y-.46)/.82)**2,.68,1)
    return key,rim,vignette
def grade(im,when='night',emotion='calm'):
    a=np.asarray(im.convert('RGB'),np.float32)/255.
    key,rim,vignette=fields(*im.size)
    l=a@np.array([.2126,.7152,.0722],np.float32)
    if when in ('night','evening'):
        # Cooler shadows, warmer bright areas, protect skin/highlight detail.
        low=(1-np.clip(l/.66,0,1))
        strength=.94 if when=='night' else .61
        exposure=(.70+.36*key)*strength+(1-strength)
        contrast=np.power(a,1.055 if when=='night' else 1.025)
        a=contrast*exposure[:,:,None]
        a+=low[:,:,None]*rim[:,:,None]*np.array([-.012,.007,.036])*strength
        a+=key[:,:,None]*np.clip(l/.60,0,1)[:,:,None]*np.array([.032,.013,-.022])*strength
        a*=vignette[:,:,None]**strength
    else:
        a=a*(.96+.065*key[:,:,None])
    if emotion in ('fear','suspense','worried','anger'):
        # Small saturation shift; do not blindly force all stories to horror.
        lum=a@np.array([.2126,.7152,.0722],np.float32)
        a=lum[:,:,None]+1.055*(a-lum[:,:,None])
    return Image.fromarray(np.uint8(np.clip(a*255+.5,0,255)),'RGB')
