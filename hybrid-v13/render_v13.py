#!/usr/bin/env python3
"""V13 continuous painted gait, expressive dialogue, isolated voice, articulated cup.
Retains V12 and the original painted design; no generative story output.
"""
from pathlib import Path
import sys, argparse, math, json, wave, subprocess
from functools import lru_cache
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, maximum_filter1d, label, binary_dilation
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.signal import butter, sosfiltfilt
from scipy.spatial import Delaunay
from PIL import Image, ImageDraw, ImageFilter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'hybrid-v12'))
import render_v12 as v12
W,H,FPS,SR=v12.W,v12.H,v12.FPS,v12.SR
RES=Image.Resampling
DURATION=24.0
# 2 seconds per view; extra time for continuous lift, sip, lower and release.
SHOTS=[('front',0,2),('side',2,4),('rear',4,6),('pair',6,10),('prop',10,15.8),('hand',15.8,17.8),('emotion',17.8,21.0),('speech',21,24)]
SPEECH_START=21.15
def smooth(x): return v12.smooth(x)
def warp_triangle(source,out,ss,dd):
    dd=np.array(dd,float);ss=np.array(ss,float)
    x0=max(0,math.floor(dd[:,0].min()));y0=max(0,math.floor(dd[:,1].min()))
    x1=min(out.width,math.ceil(dd[:,0].max())+1);y1=min(out.height,math.ceil(dd[:,1].max())+1)
    if x1<=x0 or y1<=y0:return
    matrix=np.column_stack((dd-[x0,y0],np.ones(3)))
    if abs(np.linalg.det(matrix))<.025:return
    co=np.linalg.solve(matrix,ss).T.ravel()
    mask=Image.new('L',(x1-x0,y1-y0));ImageDraw.Draw(mask).polygon([tuple(p-[x0,y0]) for p in dd],fill=255)
    patch=source.transform(mask.size,Image.Transform.AFFINE,tuple(co),RES.BICUBIC)
    out.paste(patch,(x0,y0),mask)
def warp_mesh(source,src,dst,simplices=None,canvas=None):
    out=Image.new('RGBa',canvas or source.size)
    source=source.convert('RGBa')
    if simplices is None:simplices=Delaunay(dst,qhull_options='QJ').simplices
    for ids in simplices:warp_triangle(source,out,src[ids],dst[ids])
    return out
def blend_paint(a,b,pa,pb,dst,u):
    """Geometry matched, one distance-field silhouette. No raw double-image dissolve."""
    if u<1e-6:return a.copy()
    if u>1-1e-6:return b.copy()
    corners=v12.corner_points(a.size)
    aa=np.vstack([pa,corners]);bb=np.vstack([pb,corners]);dd=np.vstack([dst,corners])
    tri=Delaunay(dd,qhull_options='QJ').simplices
    A=np.asarray(warp_mesh(a,aa,dd,tri),np.float32);B=np.asarray(warp_mesh(b,bb,dd,tri),np.float32)
    ma=A[:,:,3]>127;mb=B[:,:,3]>127
    d=(distance_transform_edt(ma)-distance_transform_edt(~ma))*(1-u)+(distance_transform_edt(mb)-distance_transform_edt(~mb))*u
    alpha=np.clip((d+.75)/1.5,0,1)*255
    # Discard tiny disconnected flecks created by occlusion boundary warps.
    labels,n=label(alpha>127)
    if n>1:
        counts=np.bincount(labels.ravel());counts[0]=0
        keep=np.isin(labels,np.flatnonzero(counts>=max(14,counts.max()*.004)))
        alpha*=binary_dilation(keep,iterations=2)
    mix=A*(1-u)+B*u
    rgb=np.divide(mix[:,:,:3]*255,mix[:,:,3,None],out=np.zeros_like(mix[:,:,:3]),where=mix[:,:,3,None]>.01)
    return Image.fromarray(np.dstack([np.clip(rgb,0,255),alpha]).astype('uint8'),'RGBA')
# Manually inspected landmarks on the 220-pixel diagnostic atlas: head,
# shoulders, elbow/wrist/fingers, waist, hem, knees, ankles, foot tips.
FRONT=[
[(110,7),(110,24),(110,39),(96,48),(128,48),(85,88),(77,113),(76,127),(137,80),(143,96),(141,108),(110,87),(110,132),(87,148),(136,148),(102,176),(103,201),(104,212),(119,176),(119,196),(119,204)],
[(110,7),(110,24),(110,39),(97,49),(128,49),(85,86),(78,111),(78,126),(137,81),(137,97),(137,108),(110,87),(110,132),(88,148),(136,150),(101,174),(106,201),(106,212),(118,171),(118,186),(116,195)],
[(112,7),(112,24),(112,39),(97,48),(128,48),(86,82),(81,99),(81,111),(139,87),(145,113),(145,127),(111,87),(111,132),(88,149),(138,149),(103,176),(104,196),(104,204),(119,176),(119,202),(119,212)],
[(111,7),(111,24),(111,39),(96,48),(128,48),(91,80),(88,98),(88,108),(138,87),(142,112),(143,126),(111,87),(111,132),(88,148),(138,149),(104,171),(105,187),(105,196),(119,175),(118,201),(118,211)]]
REAR=[
[(110,7),(110,23),(110,40),(94,49),(127,49),(85,89),(80,111),(79,123),(137,91),(144,116),(145,127),(110,87),(110,133),(84,150),(135,150),(101,175),(105,200),(104,213),(119,175),(119,191),(119,201)],
[(110,7),(110,23),(110,40),(94,49),(127,49),(85,88),(81,110),(80,120),(138,93),(144,115),(145,128),(110,87),(110,132),(86,150),(137,151),(103,173),(103,190),(103,204),(118,180),(119,204),(120,213)],
[(111,7),(111,23),(111,40),(96,49),(128,49),(84,91),(78,114),(76,126),(137,89),(140,111),(140,122),(110,87),(110,133),(86,149),(137,151),(102,176),(104,191),(104,201),(118,177),(118,202),(118,213)],
[(110,7),(110,23),(110,40),(95,49),(127,49),(85,92),(80,115),(78,125),(138,89),(142,111),(142,122),(110,87),(110,133),(86,150),(136,150),(102,176),(105,201),(105,211),(119,172),(119,190),(119,204)]]
# Near/far chains tracked through the crossing poses; hips remain in one canvas.
# During a half-cycle the near arm and leg move in opposite directions.
SIDE=[
[(110,7),(120,24),(110,40),(102,49),(120,51),(87,81),(75,108),(70,123),(133,82),(155,97),(160,107),(110,89),(108,130),(80,145),(139,145),(89,178),(61,201),(79,211),(137,173),(151,200),(172,198)],
[(110,7),(120,24),(110,40),(101,49),(121,51),(93,81),(82,108),(79,120),(132,80),(148,96),(151,111),(110,89),(109,130),(82,145),(139,145),(98,175),(67,190),(73,205),(124,175),(131,204),(152,210)],
[(110,7),(121,24),(111,40),(103,49),(121,51),(97,85),(95,111),(94,124),(133,82),(144,96),(149,108),(111,89),(110,130),(81,145),(140,145),(112,175),(94,184),(95,197),(111,177),(111,204),(130,210)],
[(111,7),(121,24),(111,40),(103,49),(122,51),(116,82),(129,105),(136,115),(105,83),(90,101),(86,118),(111,89),(110,130),(83,145),(140,145),(139,175),(151,201),(173,198),(91,177),(76,196),(89,211)],
[(111,7),(121,24),(111,40),(102,49),(121,51),(117,83),(129,104),(137,114),(104,81),(91,103),(87,120),(111,89),(110,130),(82,145),(140,145),(137,176),(151,201),(172,198),(88,177),(61,201),(79,211)],
[(110,7),(121,24),(110,40),(102,49),(121,51),(111,83),(126,105),(131,116),(101,82),(91,103),(87,119),(111,89),(109,130),(82,145),(139,145),(124,178),(132,204),(152,210),(97,175),(67,190),(73,205)],
[(110,7),(121,24),(110,40),(102,49),(121,51),(108,83),(115,108),(116,121),(131,83),(149,100),(152,111),(110,89),(109,130),(83,145),(140,145),(109,177),(111,204),(130,210),(129,173),(120,192),(123,197)],
[(110,7),(120,24),(110,40),(102,49),(121,51),(87,81),(75,108),(70,122),(134,82),(155,98),(160,110),(110,89),(109,130),(81,145),(139,145),(89,177),(61,201),(79,211),(136,174),(151,200),(172,198)]]
class Gait:
    def __init__(self,base):
        self.img={'front':v12.atlas('views',4)[:4],'rear':v12.atlas('views',4)[4:],'side':base.side}
        self.pts={}; self.curves={}
        for name,pts in [('front',FRONT),('rear',REAR),('side',SIDE)]:
            size=self.img[name][0].size
            # equalize 443/444px atlas cells, so crops never resize at a pose boundary.
            self.img[name]=[v12.resize(im,size) if im.size!=size else im for im in self.img[name]]
            p=np.array(pts,float)*np.array(size)/220
            self.pts[name]=p
            self.curves[name]=CubicSpline(np.arange(len(p)+1),np.concatenate([p,p[:1]],axis=0),axis=0,bc_type='periodic')
        self.dist=np.array([0,24,45,85,91,117,156,176,182],float)*self.img['side'][0].width/220
        self.root_curve=PchipInterpolator(np.arange(9),self.dist)
        self.floor_curve=CubicSpline(np.arange(9),np.array(base.floor+[base.floor[0]],float),bc_type='periodic')
    def pose(self,name,q):
        # Native 30 distinct frame positions per second. No held key index.
        period=1.08 if name!='side' else 1.36;count=len(self.img[name])
        cyc=q/period;cycle=math.floor(cyc);phase=(cyc-cycle)*count
        k=int(phase);j=(k+1)%count;u=phase-k
        target=self.curves[name](phase)
        # Avoid overshoot of small joints/feet; blend geometry stays near the
        # authored neighboring poses during large silhouette changes.
        p=self.pts[name];linear=p[k]*(1-u)+p[j]*u
        target=np.clip(target,linear-5,linear+5)
        im=blend_paint(self.img[name][k],self.img[name][j],p[k],p[j],target,u)
        if name=='side':
            dist=cycle*self.dist[-1]+float(self.root_curve(phase))
            ground=float(self.floor_curve(phase))
            # Continuous world root and following camera, not stepped pose positions.
            world=250+dist*1.36;pan=(q/period)*self.dist[-1]*1.36*.75
            root=world-pan
            pos=(root-110*self.img[name][0].width/220*1.36,1100-ground*1.36)
            scale=1.36;floor=1100
        else:
            v=q/2;scale=1.38+.22*v if name=='front' else 1.60-.21*v
            floor=1050+61*v if name=='front' else 1111-61*v
            # Source art is a full fixed canvas, not re-trimmed in every pose.
            ground=im.height*(211.0/220)
            pos=(360-im.width*scale/2+2*math.sin(q*6),floor-ground*scale)
            root=360;world=root;pan=0
        return im,scale,pos,floor,{'pose_a':k,'pose_b':j,'inbetween':float(u),'phase_continuous':phase,'root_world_x':float(world),'camera_follow_x':float(pan),'ground_y':float(floor),'root_screen_x':float(root)}
# Independently painted table and clay cup; manipulate the SAME exposed arm.
def polygon_mask(size,pts):
    mask=Image.new('L',size);ImageDraw.Draw(mask).polygon([tuple(p) for p in pts],fill=255);return mask
def masked(im,mask):
    out=im.copy();arr=np.asarray(im.getchannel('A'),dtype=np.float32)*np.asarray(mask,dtype=np.float32)/255
    out.putalpha(Image.fromarray(arr.astype('uint8')));return out
def angle(v):return math.atan2(v[1],v[0])
def unit(a):return np.array([math.cos(a),math.sin(a)])
def ik(shoulder,wrist,l1,l2):
    delta=np.array(wrist)-shoulder;d=float(np.linalg.norm(delta));direction=delta/max(d,1e-6)
    d=max(abs(l1-l2)+.05,min(l1+l2-.08,d));wrist=shoulder+direction*d
    along=(l1*l1-l2*l2+d*d)/(2*d);height=math.sqrt(max(0,l1*l1-along*along))
    elbow=shoulder+direction*along+np.array([-direction[1],direction[0]])*height
    return elbow,wrist
def ribbons(points,widths):
    result=[]
    for i,p in enumerate(points):
        t=np.array(points[min(i+1,len(points)-1)])-np.array(points[max(i-1,0)])
        n=np.array([-t[1],t[0]])/max(np.linalg.norm(t),1e-6)
        result.extend([np.array(p)-n*widths[i],np.array(p),np.array(p)+n*widths[i]])
    return np.array(result)
class CupRig:
    """One table, one cup, one arm and continuous 2-bone IK. All textures from V12."""
    def __init__(self):
        self.cell=v12.atlas('prop',2)[0]
        self.factor=np.array(self.cell.size)/[330,360]
        im=self.cell
        # Split only along the original sleeve opening and transparent space.
        ap=np.array([(139,111),(149,105),(157,113),(180,128),(199,133),(228,133),(229,160),(194,165),(166,146),(150,134),(141,123),(139,116)],float)*self.factor
        m=polygon_mask(im.size,ap)
        self.arm=masked(im,m)
        # Body lies left of table; subtract arm, preserve torso and supporting arm.
        bm=polygon_mask(im.size,np.array([(0,0),(168,0),(168,360),(0,360)])*self.factor)
        ba=np.asarray(bm,dtype=np.int16)-np.asarray(m,dtype=np.int16)
        self.body=masked(im,Image.fromarray(np.clip(ba,0,255).astype('uint8')))
        # Table is static, including tabletop behind the cup; cup separated
        # from upper silhouette, preserving wood texture.
        tm=polygon_mask(im.size,np.array([(165,175),(300,175),(300,360),(165,360)])*self.factor)
        self.table=masked(im,tm)
        # Repaint just the few cup-foot pixels on the tabletop using adjacent
        # pixels from the same horizontal wooden plank, not generative fill.
        f=self.factor
        box=tuple(np.rint(np.array([239,175,262,184])*np.tile(f,2)).astype(int))
        patch=self.table.crop(box)
        self.table.paste(patch,tuple(np.rint(np.array([211,175])*f).astype(int)))
        cupbox=tuple(np.rint(np.array([212,158,233,181])*np.tile(self.factor,2)).astype(int))
        self.cup=im.crop(cupbox)
        # Strip the tiny tabletop pixels below the vessel.
        cm=polygon_mask(self.cup.size,np.array([(0,3),(3,0),(18,0),(21,3),(19,20),(17,23),(5,23),(3,20)])*self.factor)
        self.cup=masked(self.cup,cm)
        # Source centerline and actual arm lengths; width covers painted contour.
        self.shoulder=np.array([143.,110.]);self.elbow=np.array([160.,131.]);self.wrist=np.array([190.,143.]);self.l1=float(np.linalg.norm(self.elbow-self.shoulder));self.l2=float(np.linalg.norm(self.wrist-self.elbow))
        self.src_angle=angle(np.array([221.,149.])-self.wrist)
        self.widths=[12,12,15,13,12,13,14,11]
        self.src_points=self.arm_points(self.shoulder,self.elbow,self.wrist,self.src_angle,0)
        self.src_mesh=ribbons(self.src_points,self.widths)*self.factor
        self.tri=[]
        for i in range(7):
            for j in (0,1):
                a=i*3+j;b=a+1;c=a+3;d=a+4
                self.tri.extend([(a,b,c),(b,d,c)])
        self.tri=np.array(self.tri)
        # Continuous pickup and return tracks: wrist centre + hand angle. Cup
        # centre is derived from the SAME wrist transform while held.
        self.times=np.array([0,.48,.82,1.55,2.05,2.58,3.30,3.85,4.65,4.96,5.8])
        self.wrists=np.array([[190,143],[178,156],[178,156],[152,96],[152,96],[150,66],[150,66],[152,96],[178,156],[178,156],[190,143]],float)
        self.angles=np.radians([11,8,8,-47,-47,-114,-114,-47,8,8,11])
        self.wcurve=PchipInterpolator(self.times,self.wrists,axis=0)
        self.acurve=PchipInterpolator(self.times,self.angles)
        self.table_cup_center=self.grip_center(self.wrists[1],self.angles[1])
    def arm_points(self,s,e,w,a,curl):
        u1=(e-s)/max(np.linalg.norm(e-s),1e-6);u2=(w-e)/max(np.linalg.norm(w-e),1e-6);u3=unit(a)
        return np.array([s-u1*7,s,(s+e)*.5,e,(e+w)*.5,w,w+u3*17,w+u3*(35-4*curl)])
    def grip_center(self,w,a):return np.asarray(w)+unit(a)*21+unit(a+math.pi/2)*(5.2+4.5*smooth((a-math.radians(-47))/math.radians(55)))
    def pose(self,t):
        t=float(np.clip(t,0,5.8));desired=self.wcurve(t);a=float(self.acurve(t))
        e,w=ik(self.shoulder,desired,self.l1,self.l2)
        grip=smooth((t-.38)/.32)*(1-smooth((t-4.85)/.35))
        dst=ribbons(self.arm_points(self.shoulder,e,w,a,grip),self.widths)*self.factor
        arm=warp_mesh(self.arm,self.src_mesh,dst,self.tri,canvas=self.cell.size).convert('RGBA')
        take=.82;put=4.65
        held=take<=t<put
        # Cup constrained to hand from the exact tabletop contact start/end;
        # keep it motionless on table before/after, and avoid any duplication.
        contact_e,contact_w=ik(self.shoulder,self.wrists[1],self.l1,self.l2)
        table_c=self.grip_center(contact_w,self.angles[1])
        cup_c=self.grip_center(w,a) if held else table_c
        tilt=55*smooth((t-2.05)/.53)*(1-smooth((t-3.30)/.55)) if held else 0.
        # Table-top position fixed; y is registered to its upper plane.
        # Original cup's painted vessel contains no explicit visible water.
        cup=self.cup.rotate(tilt,resample=RES.BICUBIC,expand=True)
        c=np.array(cup_c)*self.factor
        pos=(round(c[0]-cup.width/2),round(c[1]-cup.height/2))
        out=Image.new('RGBA',self.cell.size);out.alpha_composite(self.table);out.alpha_composite(self.body)
        out.alpha_composite(cup,pos)
        out.alpha_composite(arm)
        return out,{'cup_center':[float(x) for x in cup_c],'arm_wrist':[float(x) for x in w],'arm_elbow':[float(x) for x in e],'cup_tilt_degrees':float(tilt),'owner':'hand' if held else 'table','grip':float(grip),'cup_count':1,'action':'pickup' if t<1.55 else 'hold' if t<2.05 else 'sip' if t<3.3 else 'return' if t<4.65 else 'release','table_static':True}
def strip_tri(n):
    tris=[]
    for i in range(n-1):
        for j in (0,1):
            a=i*3+j;tris.extend([(a,a+1,a+3),(a+1,a+4,a+3)])
    return np.array(tris)
class PaintedStrip:
    def __init__(self,cell,poly,points,widths):
        self.cell=cell;self.factor=np.array(cell.size)/220
        self.mask=polygon_mask(cell.size,np.array(poly)*self.factor)
        self.paint=masked(cell,self.mask)
        self.src=ribbons(np.array(points,float),widths)*self.factor
        self.widths=widths;self.tri=strip_tri(len(points))
    def pose(self,points):
        tgt=ribbons(np.array(points,float),self.widths)*self.factor
        return warp_mesh(self.paint,self.src,tgt,self.tri,self.cell.size).convert('RGBA')
def chain_points(s,e,w,tip):
    s,e,w,tip=map(lambda x:np.array(x,float),(s,e,w,tip))
    u=(e-s)/np.linalg.norm(e-s);v=(tip-w)/np.linalg.norm(tip-w)
    return [s-u*7,s,(s+e)*.5,e,(e+w)*.5,w,(w+tip)*.5,tip+v*5]
class SideWalk:
    """Painted four-limb gait: explicit stance, continuous ankle arc, no topology morph."""
    period=1.27;stride=47.;stance=.60;floor=210.
    def __init__(self,cell):
        self.cell=cell;f=np.array(cell.size)/220;self.factor=f
        self.leg_a=PaintedStrip(cell,[(78,140),(112,143),(94,179),(76,197),(85,211),(81,216),(48,215),(47,204),(58,188),(70,167)],chain_points([94,146],[79,173],[62,199],[78,209]),[17,17,15,13,13,11,11,11])
        self.leg_b=PaintedStrip(cell,[(111,140),(140,139),(148,172),(160,187),(179,194),(179,204),(155,216),(144,213),(138,193),(124,173)],chain_points([121,143],[137,172],[151,199],[172,198]),[17,17,15,13,13,12,12,11])
        self.arm_a=PaintedStrip(cell,[(88,63),(102,67),(98,79),(89,98),(80,112),(78,122),(72,129),(64,127),(63,118),(70,106),(79,88),(86,70)],chain_points([95,67],[86,88],[75,108],[70,123]),[9,10,10,9,8,7,7,7])
        self.arm_b=PaintedStrip(cell,[(125,64),(134,64),(139,79),(151,90),(163,99),(166,109),(160,115),(150,110),(142,102),(131,91),(123,79)],chain_points([129,68],[139,85],[152,99],[160,109]),[9,9,9,8,8,7,7,7])
        # Use only upper garment. Paint of the leg under skirt is replaced by
        # the articulated leg layers, with both roots naturally occluded.
        upper=polygon_mask(cell.size,np.array([(0,0),(220,0),(220,153),(0,153)])*f)
        alpha=np.array(upper,dtype=np.int16)
        for strip in (self.arm_a,self.arm_b):
            alpha-=np.array(strip.mask,dtype=np.int16)
        # Preserve full original hem even where leg masks overlap.
        rgb=np.asarray(cell.convert('RGB'),dtype=np.int16); yy=np.arange(cell.height)[:,None]/f[1]
        green=(rgb[:,:,1]>rgb[:,:,0]*.93)&(yy>138)
        alpha[green]=0
        self.torso=masked(cell,Image.fromarray(np.clip(alpha,0,255).astype('uint8')))
    def foot(self,phase):
        if phase<self.stance:
            f=phase/self.stance;x=self.stride/2-self.stride*f
            lift=0.;pitch=math.radians(-13*(1-smooth(f/.18))+18*smooth((f-.78)/.22));planted=True
        else:
            u=(phase-self.stance)/(1-self.stance)
            # Hermite swing starts/ends at stance velocity; no sudden root jump.
            m=-self.stride/self.stance*(1-self.stance)
            x=(2*u**3-3*u*u+1)*(-self.stride/2)+(u**3-2*u*u+u)*m+(-2*u**3+3*u*u)*(self.stride/2)+(u**3-u*u)*m
            lift=18*math.sin(math.pi*u)**2
            pitch=math.radians(18*(1-smooth(u/.5))-13*smooth((u-.45)/.55));planted=False
        y=self.floor-10-lift-max(0,16*math.sin(pitch))
        return x,y,pitch,planted
    def leg(self,strip,hip,phase):
        x,y,pitch,on=self.foot(phase);ankle=np.array([110+x,y])
        # Knee bends forward during swing, maintaining actual segment lengths.
        d=ankle-hip;ln=np.linalg.norm(d);dir=d/max(ln,.01);l1,l2=32.,30.
        ln=np.clip(ln,abs(l1-l2)+.1,l1+l2-.05);ankle=hip+dir*ln
        along=(l1*l1-l2*l2+ln*ln)/(2*ln)
        knee=hip+dir*along+np.array([dir[1],-dir[0]])*math.sqrt(max(0,l1*l1-along*along))
        toe=ankle+unit(pitch)*20
        return strip.pose(chain_points(hip,knee,ankle,toe)),{'ankle':ankle.tolist(),'knee':knee.tolist(),'contact':on,'pitch':float(pitch)}
    def arm(self,strip,shoulder,phase,near):
        # Opposite to corresponding leg: 25 degree shoulder swing with modest
        # elbow bend and delayed finger follow-through.
        theta=math.pi/2+math.radians(25)*math.cos(2*math.pi*phase)
        bend=-math.radians(12+7*(1+math.cos(2*math.pi*phase))/2)
        elbow=shoulder+unit(theta)*23
        wrist=elbow+unit(theta+bend)*23
        tip=wrist+unit(theta+bend+.13*math.sin(2*math.pi*phase))*14
        return strip.pose(chain_points(shoulder,elbow,wrist,tip))
    def pose(self,q):
        phase=q/self.period%1;other=(phase+.5)%1;bob=1.7*math.cos(4*math.pi*phase)
        fa,ta=self.leg(self.leg_a,np.array([107.,142.+bob]),other)
        nb,tb=self.leg(self.leg_b,np.array([114.,142.+bob]),phase)
        armb=self.arm(self.arm_b,np.array([129.,68.+bob]),other,False)
        arma=self.arm(self.arm_a,np.array([95.,67.+bob]),phase,True)
        out=Image.new('RGBA',self.cell.size);out.alpha_composite(fa);out.alpha_composite(nb);out.alpha_composite(armb);out.alpha_composite(self.torso,(0,round(bob*self.factor[1])));out.alpha_composite(arma)
        # Local foot coordinate + world displacement stay constant throughout
        # a stance (except the heel/toe pivot and full-extension clamp).
        world=q/self.period*self.stride/self.stance
        return out,{'near_leg':tb,'far_leg':ta,'world_distance':float(world),'gait_phase':phase}
# Lips are shifted by geometry before texture blend; eye/brow acting is a
# separate painted region. Explicit pauses / bilabials still close.
MOUTH_POINTS=np.array([
[(209,194),(247,194),(227,183),(227,204),(227,190),(227,197)],
[(210,194),(247,194),(227,179),(227,216),(227,187),(227,208)],
[(210,193),(249,193),(227,181),(227,209),(227,188),(227,201)],
[(202,190),(252,191),(227,180),(227,210),(227,187),(227,201)],
[(211,197),(244,197),(227,180),(227,212),(227,188),(227,203)],
[(216,195),(240,196),(227,183),(227,207),(227,191),(227,200)],
[(209,194),(247,194),(227,180),(227,212),(227,188),(227,204)],
[(204,194),(253,195),(227,184),(227,205),(227,190),(227,199)]],float)
MOUTH_BOX=(171,156,284,242)
def face_patch_mask(size,boxes,blur=5):
    mask=Image.new('L',size);d=ImageDraw.Draw(mask)
    for box in boxes:d.ellipse(box,fill=255)
    return mask.filter(ImageFilter.GaussianBlur(blur))
def clean_voice(speech):
    """Sample-count-preserving dialogue restoration. Quiet interval cleanup,
    short transient suppression in HF residual, no rhythmic effects.
    """
    y=np.array(speech.pcm,dtype=np.float64)
    high=sosfiltfilt(butter(4,3000,btype='highpass',fs=SR,output='sos'),y)
    # Preserve lower bands, gently limit unusual isolated high-frequency
    # transients relative to local 15 ms energy (not a global consonant mute).
    rms=np.sqrt(gaussian_filter1d(high*high,SR*.006)+1e-10)
    threshold=np.maximum(.023,3.0*rms)
    attenuation=np.minimum(1,threshold/(abs(high)+1e-8))
    attenuation=gaussian_filter1d(attenuation,SR*.0007)
    y=y-high*(1-attenuation)
    # Only intervals acoustically classified REST are reduced, with raised
    # cosine fades at each boundary. Real consonants keep their exact timing.
    env=np.ones(len(y))
    for seg in speech.track.seg:
        if seg['phone']!='REST':continue
        a,b=seg['start_sample'],seg['end_sample'];length=b-a
        if length<.045*SR:continue
        fade=min(int(.018*SR),length//3);w=np.zeros(length)
        if a>0:w[:fade]=.5+.5*np.cos(np.linspace(0,np.pi,fade))
        if b<len(y):w[-fade:]=.5-.5*np.cos(np.linspace(0,np.pi,fade))
        env[a:b]=w
    y*=env
    # A few milliseconds at WAV endpoints; no time contraction or expansion.
    edge=round(.008*SR);y[:edge]*=np.linspace(0,1,edge);y[-edge:]*=np.linspace(1,0,edge)
    return np.clip(y*.94,-.85,.85).astype(np.float32)
class ExpressiveSpeech:
    def __init__(self,source=None):
        self.source=source or v12.Speech()
        self.pcm=clean_voice(self.source);self.total=self.source.total
        self.base=self.source.base;self.mouth=[im.crop(MOUTH_BOX) for im in self.source.keys]
        self.mpts=MOUTH_POINTS.copy()-np.array(MOUTH_BOX[:2])
        # Concerned /i/ is painted from the existing narrow-teeth pose, not
        # from the broad grin. Geometry makes it slightly wider and open,
        # keeping teeth readable without a happy expression.
        src=self.mpts[7].copy();dst=src.copy();dst[0,0]-=1;dst[1,0]+=1
        dst[:2,1]+=1.7;dst[2,1]-=2;dst[3,1]+=2;dst[5,1]+=1.5
        c=v12.corner_points(self.mouth[7].size)
        self.mouth[3]=warp_mesh(self.mouth[7],np.vstack([src,c]),np.vstack([dst,c])).convert('RGBA')
        self.mpts[3]=dst
        # Register a real independently painted worried upper face. Keep the
        # original bindi, skin contour, nose, hair and mouth; eye patch only.
        emotion=v12.atlas('emotion',2)[2]
        donor=v12.resize(emotion,self.base.size)
        # Fear portrait bindi x~234, y~109; neutral x~227, y~114.
        reg=Image.new('RGBA',self.base.size);reg.alpha_composite(donor,(-7,5))
        mask=face_patch_mask(self.base.size,[(174,103,221,153),(236,103,282,153)],5)
        self.worry=Image.composite(reg,self.base,mask)
        self.mouth_mask=face_patch_mask(self.base.size,[(185,165,272,238)],6.5)
        self.neutral_mask=face_patch_mask(self.base.size,[(181,161,276,242)],7.5)
        self.curve=[(0,.32),(.25,.40),(.45,.68),(.72,.78),(1.0,.50),(1.20,.57),(1.45,.78),(1.73,.84),(1.93,.78),(2.35,.52)]
        self.times=np.array([a for a,b in self.curve]);self.expr=PchipInterpolator(self.times,[b for a,b in self.curve])
    def sample(self,t):
        n=round((t-SPEECH_START)*SR);q=(t-SPEECH_START)
        # Reuse trusted acoustic alignment with an explicit local clock.
        s=self.source.sample(v12.SPEECH_START+q)
        s['sample']=n
        # Interpolate mouth geometry across phone transitions on each frame,
        # including a short approach to quiet mouth, without swallowing stops.
        if 0<=n<self.total:
            import bisect
            i=bisect.bisect_right(self.source.track.ends,n)
            seg=self.source.track.seg[i];duration=seg['end_sample']-seg['start_sample']
            art=s['art'];weights=[[art,1.]]
            if s['viseme'] not in ('REST','MBP'):
                for j,bound in [(i-1,seg['start_sample']),(i+1,seg['end_sample'])]:
                    if 0<=j<len(self.source.track.seg):
                        other=self.source.track.seg[j];d=other['end_sample']-other['start_sample']
                        reach=min(1100,duration//2,d//2);gap=abs(n-bound)
                        dest=v12.ART[self.source.track.names[j]]
                        if reach>0 and gap<reach and art!=dest:
                            u=.5*(1-smooth(gap/reach));weights=[[art,1-u],[dest,u]];break
            s['weights']=weights
        return s
    def blink(self,im,t):
        # One spontaneous blink inside the real between-question pause, not
        # a repeating blink oscillator. Compress lid aperture with local mesh.
        q=t-SPEECH_START;v=max(0,1-abs(q-1.01)/.10);v=smooth(v)
        if v<=0:return im,0.
        out=im.copy()
        for cx,cy in [(195,132),(259,132)]:
            w,h=48,32;box=(cx-w//2,cy-h//2,cx+w//2,cy+h//2);crop=im.crop(box)
            src=np.array([(0,0),(w/2,0),(w,0),(0,h),(w/2,h),(w,h),(0,h/2),(w,h/2),(w*.20,h/2-5),(w*.80,h/2-5),(w*.20,h/2+5),(w*.80,h/2+5),(w/2,h/2)],float)
            dst=src.copy();dst[8:12,1]=h/2+(src[8:12,1]-h/2)*(1-.86*v)
            patch=warp_mesh(crop,src,dst).convert('RGBA');out.paste(patch,box[:2])
        return out,float(v)
    def portrait(self,t):
        st=self.sample(t);q=t-SPEECH_START
        emotion=float(self.expr(np.clip(q,self.times[0],self.times[-1])))
        # Worried brows persist while mouth pauses. Small accent on second
        # question, and eye closure in a genuine inter-utterance pause.
        im=Image.blend(self.base,self.worry,emotion)
        ws=st['weights'];a=ws[0][0];mouth=self.mouth[a]
        if len(ws)>1:
            b,u=ws[1];target=self.mpts[a]*(1-u)+self.mpts[b]*u
            mouth=blend_paint(self.mouth[a],self.mouth[b],self.mpts[a],self.mpts[b],target,u)
        # Constrain broad EE smile shape into more concerned, conversational
        # lip corners rather than switching the whole face to a smile.
        if a==3 and len(ws)==1:
            src=self.mpts[a].copy();dst=src.copy()
            dst[0,0]+=3*emotion;dst[1,0]-=3*emotion;dst[:2,1]+=2.2*emotion
            corners=v12.corner_points(mouth.size);mouth=warp_mesh(mouth,np.vstack([src,corners]),np.vstack([dst,corners])).convert('RGBA')
        layer=im.copy();layer.paste(mouth,MOUTH_BOX[:2]);im=Image.composite(layer,im,self.mouth_mask)
        im,blink=self.blink(im,t)
        st.update(expression='concerned_question',brow_weight=emotion,blink=blink,head_nod=1.7*math.sin(max(0,q)*5.2)*emotion)
        return im,st
def shot_at(t):
    for n,a,b in SHOTS:
        if a<=t<b:return n,t-a
    raise ValueError(t)
class Engine:
    def __init__(self,speech=None):
        self.base=v12.Engine();self.gait=Gait(self.base);self.side=SideWalk(self.base.side[0]);self.cup=CupRig();self.speech=speech or ExpressiveSpeech()
    def frame(self,t):
        name,q=shot_at(t) if t<DURATION else ('speech',t-21);st={'scene':name,'phase':q}
        # Keep known-good V12 shots, retime emotions smoothly.
        if name=='pair':
            im,old=self.base.frame(4.5+q);st.update(old);st['phase']=q;return im,st
        if name=='hand':
            im,old=self.base.frame(12.5+q);st.update(old);st['phase']=q;return im,st
        if name=='emotion':
            im,old=self.base.frame(14.5+q*4/3.2);st.update(old);st['phase']=q;return im,st
        scene=self.base.bg.copy();floor=None;cam=1.025;kind='body';shadow=True
        if name in ('front','rear'):
            actor,scale,pos,floor,gs=self.gait.pose(name,q);st.update(gs)
            kind='rear' if name=='rear' else 'body'
        elif name=='side':
            actor,gs=self.side.pose(q);st.update(gs);scale=1.60
            world=gs['world_distance']*self.side.factor[0]*scale
            pan=world*.74
            root=216+world-pan
            x=root-110*self.side.factor[0]*scale
            floor=1100;y=floor-self.side.floor*self.side.factor[1]*scale
            pos=(x,y);st.update(root_world_x=216+world,root_screen_x=root,camera_follow_x=pan,ground_y=floor,phase_continuous=gs['gait_phase'])
        elif name=='prop':
            actor,cs=self.cup.pose(q);st.update(cs);scale=1.13
            # Fixed full canvas and table position throughout entire action.
            pos=(360-actor.width*scale/2,1102-340*self.cup.factor[1]*scale);floor=1102;kind='prop';cam=1.02
        else:
            actor,ss=self.speech.portrait(t+.5/FPS);st.update(ss)
            scene=self.base.bg_close.copy();scale=2.67;pos=(360-227*scale,110+ss['head_nod'])
            shadow=False;kind='portrait';cam=1.035+.018*smooth(q/3)
        # The planted cup/table is not deformed by secondary mesh; keep
        # rigid props and independent visual ownership throughout the take.
        if name!='prop':actor=v12.secondary(actor,q,kind)
        actor=v12.resize(actor,(round(actor.width*scale),round(actor.height*scale)))
        actor=v12.apply_light(actor,1.015 if name=='speech' else 1)
        pos=tuple(round(x) for x in pos)
        if shadow:
            v12.contact_shadow(scene,actor,pos,floor)
            if name=='side':
                foot_shadow=Image.new('RGBA',scene.size);d=ImageDraw.Draw(foot_shadow)
                for leg in (st['near_leg'],st['far_leg']):
                    if leg['contact']:
                        sx=pos[0]+(leg['ankle'][0]+8)*self.side.factor[0]*scale
                        d.ellipse((sx-25,floor-7,sx+25,floor+6),fill=(49,36,24,70))
                scene.alpha_composite(foot_shadow.filter(ImageFilter.GaussianBlur(5)))
        scene.alpha_composite(actor,pos)
        hw,hh=W/(2*cam),H/(2*cam)
        scene=scene.transform((W,H),Image.Transform.EXTENT,(360-hw,640-hh,360+hw,640+hh),RES.BICUBIC)
        st.update(actor_position=pos,camera_zoom=cam,shadow=shadow,transition='continuous',light='warm_side_key')
        return scene.convert('RGB'),st
def make_audio(path,speech):
    n=round(DURATION*SR);t=np.arange(n)/SR
    # Quiet non-percussive original background, gently faded before dialogue.
    envelope=np.minimum(1,t/.5)*np.clip((20.8-t)/.6,0,1)
    bed=(np.sin(2*np.pi*130.81*t)+.30*np.sin(2*np.pi*196*t)+.17*np.sin(2*np.pi*261.62*t))*.014*envelope
    # No taps, footsteps, or sound-effect percussion anywhere near speech.
    # No compressed sidechain step. Both music and noise are exactly zero
    # during the entire exchange; only the restored Hindi voice remains.
    start=round(SPEECH_START*SR);bed[start:start+speech.total]+=speech.pcm
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR);f.writeframes((np.clip(bed,-.98,.98)*32767).astype('<i2').tobytes())
    return bed
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);ap.add_argument('--preview',action='store_true');a=ap.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    e=Engine()
    if a.preview:
        ts=[.13,.34,.61,1.16,2.1,2.3,2.5,2.7,3.0,3.3,3.6,3.9,4.2,4.6,5.2,5.7,10.1,10.6,11.2,11.85,12.6,13.5,14.6,15.5,21.38,21.58,21.76,22.16,22.5,22.78,23.01,23.45]
        sheet=Image.new('RGB',(144*8,275*4),'#d8cabe');d=ImageDraw.Draw(sheet)
        for i,t in enumerate(ts):
            im,st=e.frame(t);x=i%8*144;y=i//8*275;sheet.paste(im.resize((144,256)),(x,y));d.text((x+2,y+256),f'{t:.2f} {st["scene"]}',fill='black')
        sheet.save(a.out/'contact.jpg',quality=90);return
    audio=a.out/'qa-audio.wav';make_audio(audio,e.speech);trace=[]
    out=a.out/'Natural-Watercolor-V13-Smooth-Motion-QA.mp4'
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(audio),'-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',str(out)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as ff:
        for i in range(round(DURATION*FPS)):
            im,st=e.frame(i/FPS);st.update(frame=i,time=i/FPS);trace.append(st);ff.stdin.write(im.tobytes())
            if i%60==0:print(f'{i}/{round(DURATION*FPS)}',flush=True)
        ff.stdin.close()
        if ff.wait():raise RuntimeError('render failed')
    (a.out/'trace.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2));print(out)
if __name__=='__main__':main()
