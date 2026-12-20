"""Continuous deterministic camera with protected head/hand/foot coverage.
A bounded whole-shot envelope prevents the camera chasing each microgesture.
"""
import math,numpy as np
from PIL import Image
from motion import clamp,ease
from kinematics import geometry,head_disc,torso_disc,world,arm_geometry
W,H=720.,1280.
def merge(boxes):
    return (min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))
def xybox(x,y,rx,ry):return (x-rx,y-ry,x+rx,y+ry)
def bounds(sc,states,whole=True):
    items=[]
    for cid,s in states.items():
        p=sc['profiles'][cid];g=geometry(p,s);z=s['root'][2]
        (x,y),(rx,ry)=head_disc(p,s,g)
        # Hair/bun, neck and ink margin beyond the collision ellipse.
        items.append(xybox(x,y,rx+20*z,ry+27*z))
        (x,y),(rx,ry)=torso_disc(p,s,g);items.append(xybox(x,y,rx+15*z,ry+12*z))
        for side in (-1,1):
            a=arm_geometry(p,s,side,sc.get('prop',{}).get('owner')==cid)
            items.extend(xybox(*a[k],22*z,22*z) for k in ('shoulder','elbow','wrist'))
            if (sc.get('prop',{}).get('owner')==cid or sc.get('studio_prop',{}).get('owner')==cid) and side==-1:
                x,y=a['wrist'];items.append(xybox(x,y+32*z,28*z,46*z))
        if whole:
            for a in g['legs'].values():
                items.extend(xybox(*world(s,a[k]),19*z,14*z) for k in ('hip','knee','ankle'))
    if sc.get('studio_prop'):
        x,y=sc['studio_prop']['point'];items.append(xybox(x,y+30,60,108))
    return merge(items)
def clipped(b):
    return tuple(clamp(v,0,W if i%2==0 else H) for i,v in enumerate(b))
def expand(b,m=16):return clipped((b[0]-m,b[1]-m,b[2]+m,b[3]+m))
def viewport(cx,cy,zoom,b):
    b=expand(b)
    zoom=min(max(1.,zoom), W/max(1.,b[2]-b[0]), H/max(1.,b[3]-b[1]))
    cw,ch=W/zoom,H/zoom
    left=clamp(cx-cw/2,max(0.,b[2]-cw),min(b[0],W-cw))
    top=clamp(cy-ch/2,max(0.,b[3]-ch),min(b[1],H-ch))
    return (left,top,left+cw,top+ch)
def center(b):return ((b[0]+b[2])/2,(b[1]+b[3])/2)
def activity(t,a,b):
    # Read-ahead and 0.9-second settle: no snapping at word boundaries.
    return ease((t-a+.65)/.95)*ease((b+.85-t)/.95)

class CameraTrack:
    def __init__(self,sc,d,timeline=None,hz=24):
        self.sc=sc;self.d=d;self.timeline=timeline
        self.physical=bool(sc.get('studio_prop')) or any(a['motion']!='idle' or a.get('actions') for a in sc['cast'])
        self.boxes=[];self.upper=[];self.subjects={cid:[] for cid in sc['profiles']}
        for t in np.linspace(0,sc['duration'],max(2,math.ceil(sc['duration']*hz)+1)):
            states=d.scene_states(float(t),sc.get('start_sample',0)+round(t*24000),timeline)
            self.boxes.append(bounds(sc,states));self.upper.append(bounds(sc,states,False))
            for cid,s in states.items():
                self.subjects[cid].append(head_disc(sc['profiles'][cid],s)[0])
        self.full=merge(self.boxes);self.mid=merge(self.upper)
        self.protected=self.full if self.physical else self.mid
        self.focus={cid:np.asarray(q).mean(axis=0) for cid,q in self.subjects.items()}
        self.rows=sc.get('rows') or [{'character':r['character'],'local_start':r['at'],'local_end':min(sc['duration'],r['at']+r['max'])} for r in sc.get('dialogue',[])]
    def at(self,t):
        sc=self.sc;t=clamp(t,0,sc['duration']);cx,cy=center(self.protected)
        # Long cosine-like push in; physical full-body coverage always wins.
        start=1.04;end=1.16 if self.physical else 1.27
        z=start+(end-start)*ease(t/max(.01,sc['duration']))
        weights=[(r['character'],activity(t,r['local_start'],r['local_end'])) for r in self.rows]
        total=sum(w for _,w in weights)
        if total>1e-9:
            norm=max(1.,total)
            dx=sum((self.focus[c][0]-cx)*w for c,w in weights)/norm
            dy=sum((self.focus[c][1]+(160 if self.physical else 110)-cy)*w for c,w in weights)/norm
            strength=.12 if self.physical else .24
            cx+=strength*dx;cy+=strength*dy;z+=(.10 if self.physical else .28)*min(1.,total)
        mode='action-wide' if self.physical else ('dialogue-medium' if total>.12 else 'establishing')
        return viewport(cx,cy,z,self.protected),mode
    def paint(self,im,t):
        b,mode=self.at(t);w,h=im.size
        src=(b[0]*w/W,b[1]*h/H,b[2]*w/W,b[3]*h/H)
        return im.transform(im.size,Image.Transform.EXTENT,src,resample=Image.Resampling.BICUBIC),mode
    def audit(self,hz=60):
        worst=0.;overflow=0;maxspeed=0.;maxzoom=0.;last=None;count=0
        for t in np.linspace(0,self.sc['duration'],max(2,math.ceil(self.sc['duration']*hz)+1)):
            ss=self.d.scene_states(float(t),self.sc.get('start_sample',0)+round(t*24000),self.timeline)
            raw=bounds(self.sc,ss,self.physical);b=clipped(raw);v,_=self.at(float(t));count+=1
            worst=max(worst,v[0]-b[0],v[1]-b[1],b[2]-v[2],b[3]-v[3])
            overflow+=int(raw!=b)
            if last:
                old,prev=last;dt=t-prev;maxspeed=max(maxspeed,math.dist(center(old),center(v))/dt)
                maxzoom=max(maxzoom,abs(W/(v[2]-v[0])-W/(old[2]-old[0]))/dt)
            last=v,t
        return {'samples':count,'max_protected_crop_world':round(max(0,worst),5),'stage_margin_overflow_samples':overflow,'max_pan_world_per_second':round(maxspeed,3),'max_zoom_per_second':round(maxzoom,4),
                'status':'PASS' if worst<.1 and maxspeed<300 and maxzoom<1.2 else 'FAIL'}
