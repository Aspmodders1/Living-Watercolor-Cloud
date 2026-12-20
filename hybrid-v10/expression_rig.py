"""Reusable landmark-based facial controls for the original V10 painted A-pose.
Closed-lip expressions only: not visemes and not a claim of full facial acting.
"""
import math
from render_motion_test import mesh_image, smooth, gauss
# (left/right mouth corner lift, inner brow lift, outer brow lift,
#  eye openness, cheek lift, jaw/lower lip displacement)
PROFILES={
    'neutral':(-2.,0.,0.,0.,0.,0.),
    'happy':(5.5,1.,1.,-.12,2.7,0.),
    'concerned':(-5.4,7.,-2.6,.10,-.5,1.),
    'sad':(-8.,5.,-4.,-.20,-1.8,2.),
    'angry':(-4.,-6.,1.,-.25,-1.,0.),
    'alert':(-3.,6.,5.,.16,.0,0.)
}
BOX=(436,85,591,230)
EYES=((483.,135.),(545.,134.))
def clamp(x,lo,hi):return max(lo,min(hi,x))
def mix(a,b,w):
    return tuple(x*(1-w)+y*w for x,y in zip(PROFILES[a],PROFILES[b]))
def eye_displacement(x,y,cx,cy,closure):
    # Compress a true painted eye aperture into its eyelid line. Skin
    # surrounding the aperture fills the closed area continuously.
    radius=19.;half=9.;v=y-(cy+.2);a=abs(v)
    if a>=radius:return 0.
    sc=max(.045,1-.955*closure);bound=half*sc
    if a<=bound:old=a/sc
    else:old=half+(a-bound)*(radius-half)/(radius-bound)
    return (math.copysign(old,v)-v)*(1-smooth(15,25,abs(x-cx)))
def deform(im,profile,blink=0.,gaze=0.):
    smile,inner,outer,openness,cheek,jaw=profile
    blink=clamp(blink,0,1);gaze=clamp(gaze,-1,1)
    l,top,r,b=BOX;patch=im.crop(BOX);w,h=patch.size
    def fn(x,y):
        xx=x+l;yy=y+top;dx=dy=0.
        for i,(cx,cy) in enumerate(EYES):
            closure=clamp(blink-openness,0,1)
            dy+=eye_displacement(xx,yy,cx,cy,closure)
            if openness>0 and blink<.1:
                dy-=openness*(yy-cy)*gauss(xx,yy,cx,cy,17,12)
            # Pupil motion is bounded and falls to zero outside eye region.
            dx-=2.1*gaze*gauss(xx,yy,cx,cy,10.5,8)
            direction=1 if i==0 else -1
            dy+=inner*gauss(xx,yy,cx+direction*13,112,8,6.5)
            dy+=outer*gauss(xx,yy,cx-direction*14,109,10,7)
        for cx in (487.,541.):
            dy+=smile*gauss(xx,yy,cx,185,9.5,9.5)
            dy+=cheek*gauss(xx,yy,cx+( -8 if cx<510 else 8),166,13,14)
        dy-=jaw*gauss(xx,yy,515,205,22,11)
        edge=min(smooth(0,9,x),smooth(0,9,w-x),smooth(0,9,y),smooth(0,9,h-y))
        return x+edge*dx,y+edge*dy
    xs=sorted(set([0,w,*range(0,w,3)]));ys=sorted(set([0,h,*range(0,h,2)]))
    out=im.copy();out.paste(mesh_image(patch,xs,ys,fn),(l,top));return out
def performance(t):
    """Named profiles, continuous transitions; no forced alignment yet."""
    sequence=['neutral','happy','concerned','sad','angry','alert','neutral']
    k=min(len(sequence)-2,int(max(0,t)))
    u=smooth(.12,.72,max(0,t)-k)
    blink=max(math.exp(-((t-c)/.07)**2) for c in (.35,2.52,4.72,6.32))
    return mix(sequence[k],sequence[k+1],u),blink,.35*math.sin(t*1.4)
