"""Story-aware edits. No dissolves over incoming dialogue or within same setting."""
import numpy as np
from PIL import Image
from motion import ease

def choose(previous,current):
    if previous is None:return {'style':'opening','duration':0.}
    if previous['location']==current['location']:return {'style':'cut','duration':0.,'reason':'same setting; preserve identity and screen direction without double exposure'}
    # A frozen outgoing frame may only be blended under a genuinely quiet lead-in.
    first=min((r['local_start'] for r in current.get('rows',[])),default=current['duration'])
    if not current.get('rows'):first=min((r['at'] for r in current.get('dialogue',[])),default=current['duration'])
    dur=min(.42,max(0.,first-.10))
    if dur<.24:return {'style':'cut','duration':0.,'reason':'immediate dialogue; prevent ghosted lips'}
    style='paper-dissolve' if previous['mood']==current['mood'] else 'watercolor-bloom'
    return {'style':style,'duration':round(dur,5),'reason':'quiet location change; blend completes before first voice'}
def blend(previous,current,t,edit,grain):
    dur=edit['duration']
    if previous is None or not dur or t>=dur:return current
    if t<=0:return previous.copy()
    a=np.asarray(previous,dtype=np.float32);b=np.asarray(current,dtype=np.float32)
    u=t/dur;height,width=grain.shape
    # Fade through softly textured paper, not a double-exposed face or mismatched location.
    paper=np.clip(np.asarray([246.,232.,208.])[None,None,:]+grain[:,:,None]*.8,0,255)
    wash=ease(u*2) if u<.5 else ease((u-.5)*2)
    if edit['style']=='paper-dissolve':
        mask=np.full((height,width),wash,np.float32)
    else:
        yy,xx=np.mgrid[0:height,0:width]
        field=np.sqrt(((xx/max(1,width-1)-.5)*1.1)**2+((yy/max(1,height-1)-.49)*.8)**2)
        field=np.clip(field/.72+grain/max(1.,float(np.max(abs(grain))))*.055,0,1)
        mask=np.clip((1.35*wash-.175-field)/.32+.5,0,1).astype(np.float32)
    src,dest=(a,paper) if u<.5 else (paper,b)
    return Image.fromarray(np.uint8(np.clip(src+(dest-src)*mask[:,:,None],0,255)))
