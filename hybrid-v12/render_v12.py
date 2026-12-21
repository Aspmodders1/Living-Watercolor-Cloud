#!/usr/bin/env python3
"""V12 painted animation QA: reusable timed shot/pose/speech/lighting compositor.
Original whole-body art is intact. Contacts are authored keys, not arbitrary IK.
"""
from pathlib import Path
import argparse, bisect, hashlib, json, math, subprocess, sys, wave
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'lip-sync'))
from visemes import Track, classify
sys.path.insert(0,str(ROOT.parent/"hybrid-v11"))
from natural_pose_v11 import corner_points
from scipy.spatial import Delaunay
W,H,FPS=720,1280,30
SR=24000; DURATION=21.2; SPEECH_START=18.55
A=ROOT/'assets'
RES=Image.Resampling
def smooth(x):
    x=max(0,min(1,x)); return x*x*(3-2*x)
def load(name, dirs=(A,)):
    for directory in dirs:
        for ext in ('.webp','.png'):
            p=directory/(name+ext)
            if p.exists(): return Image.open(p).convert('RGBA')
    raise FileNotFoundError(name)
def atlas(name, cols, dirs=(A,)):
    im=load(name,dirs); w,h=im.size
    return [im.crop((i%cols*w//cols,i//cols*h//2,(i%cols+1)*w//cols,(i//cols+1)*h//2)) for i in range(cols*2)]
def resize(im, size):
    return im.convert('RGBa').resize(tuple(map(int,size)),RES.LANCZOS).convert('RGBA')
def trim(im):
    box=im.getchannel('A').point(lambda p:255 if p>24 else 0).getbbox()
    return im.crop(box)
def secondary(im,t,kind='body'):
    """Small localized delayed hair and fabric displacement, planted feet fixed.
    No whole-arm oscillation. Mesh is inverse sampled in premultiplied space.
    """
    w,h=im.size
    def point(x,y):
        u,v=x/w,y/h
        if kind=='hand':
            d=1.5*math.sin(2*math.pi*t*1.1)*math.exp(-((v-.22)/.27)**2)
            return x+d,y
        # Hair tip and lower garment follow the motion with distinct phase lag.
        hair_x=.45 if kind=='rear' else .33
        hair=math.exp(-((u-hair_x)/.26)**2-((v-.33)/.115)**2)
        hem=math.exp(-((v-.72)/.10)**2)*math.sin(math.pi*u)**2
        if kind=='portrait': hair=math.exp(-((u-.34)/.18)**2-((v-.77)/.23)**2);hem=0
        if kind=='pair': hair*=.5;hem*=.65
        if kind=='prop': hair*=math.exp(-((u-.29)/.25)**2);hem*=math.exp(-((u-.28)/.18)**2)
        fix=max(0,min(1,(1-v)/.17))*math.sin(math.pi*u)
        dx=fix*(2.3*hair*math.sin(t*7-.55)+3.0*hem*math.sin(t*6-1.2))
        dy=fix*.65*hair*math.sin(t*5)
        return x-dx,y-dy
    xs=list(range(0,w, max(16,w//12)))+[w];ys=list(range(0,h,max(16,h//16)))+[h]
    mesh=[]
    for x0,x1 in zip(xs,xs[1:]):
        for y0,y1 in zip(ys,ys[1:]):
            q=point(x0,y0)+point(x0,y1)+point(x1,y1)+point(x1,y0)
            mesh.append(((x0,y0,x1,y1),q))
    return im.convert('RGBa').transform(im.size,Image.Transform.MESH,mesh,RES.BICUBIC).convert('RGBA')
def single_painted_morph(a,b,pa,pb,u):
    """Geometry-matched inbetween using ONE opaque painting at every time.
    A texture switch at the matched midpoint avoids double-exposed limbs.
    """
    if u<=0:return a.convert('RGBA')
    if u>=1:return b.convert('RGBA')
    w,h=a.size
    cp=corner_points((w,h));qa=np.vstack([pa,cp]);qb=np.vstack([pb,cp]);dst=qa*(1-u)+qb*u
    src,coords=(a,qa) if u<.5 else (b,qb)
    out=Image.new('RGBa',(w,h))
    for ids in Delaunay(dst,qhull_options='QJ').simplices:
        dp=dst[ids];x0=max(0,math.floor(dp[:,0].min()));y0=max(0,math.floor(dp[:,1].min()))
        x1=min(w,math.ceil(dp[:,0].max())+1);y1=min(h,math.ceil(dp[:,1].max())+1)
        if x1<=x0 or y1<=y0:continue
        mat=np.column_stack((dp-np.array([x0,y0]),np.ones(3)))
        if abs(np.linalg.det(mat))<.01:continue
        mask=Image.new('L',(x1-x0,y1-y0));ImageDraw.Draw(mask).polygon([tuple(v-(x0,y0)) for v in dp],fill=255)
        c=np.linalg.solve(mat,coords[ids]).T.ravel()
        patch=src.transform(mask.size,Image.Transform.AFFINE,tuple(c),RES.BICUBIC)
        out.paste(patch,(x0,y0),mask)
    return out.convert('RGBA')
ART={'REST':0,'MBP':0,'AA':1,'AH':2,'KG':2,'H':2,'GENERIC':2,'EE':3,'EH':3,'Y':3,'AI':3,'OH':4,'AU':4,'OO':5,'TDN':6,'RETRO':6,'L':6,'R':6,'FV':7,'SZ':7,'SH':7}
class Speech:
    def __init__(self,path=None,alignment_path=None):
        self.path=Path(path) if path else A/'qa-dialogue.wav'
        self.alignment=json.loads((Path(alignment_path) if alignment_path else A/'qa-dialogue-alignment.json').read_text())
        self.cue=self.alignment['cue']
        with wave.open(str(self.path)) as f:
            assert f.getframerate()==SR and f.getnchannels()==1 and f.getsampwidth()==2
            self.total=f.getnframes(); self.pcm=np.frombuffer(f.readframes(self.total),'<i2').astype(np.float32)/32768
        assert self.total==self.cue['samples']
        assert hashlib.sha256(self.path.read_bytes()).hexdigest()==self.cue['source_sha256']
        self.track=Track(self.cue['segments'],self.total,SR)
        cols=atlas('viseme',4)
        # Actual mouth landmarks manually registered to neutral face; eye/bindi
        # and entire surrounding face stay on neutral original, not regenerated.
        self.base=cols[0]
        self.keys=[]
        anchors=[(227,197),(227,199),(224,198),(224,197),(227,198),(228,198),(224,198),(225,198)]
        bx,by=anchors[0]
        for i,im in enumerate(cols):
            dx,dy=anchors[i]
            donor=Image.new('RGBA',self.base.size);donor.alpha_composite(im,(bx-dx,by-dy))
            # Feathered mouth + lower lip paint, no nose, eyes or hair swap.
            mask=Image.new('L',self.base.size);d=ImageDraw.Draw(mask)
            d.ellipse((bx-38,by-23,bx+38,by+39),fill=255)
            mask=mask.filter(ImageFilter.GaussianBlur(7.0))
            self.keys.append(Image.composite(donor,self.base,mask) if i else self.base.copy())
    def sample(self,t):
        n=round((t-SPEECH_START)*SR)
        if not 0<=n<self.total:return {'phone':'REST','viseme':'REST','art':0,'sample':n,'weights':[[0,1.0]]}
        p,v,_=self.track.sample(n);i=bisect.bisect_right(self.track.ends,n)
        art=ART[v];weights=[[art,1.0]]
        s=self.track.seg[i];dur=s['end_sample']-s['start_sample']
        # Preserve the center/closure of every phone. Soft local patch blend
        # bounded by one third of either phone; never open in a quiet interval.
        if v not in ('REST','MBP'):
            for j,bound in ((i-1,s['start_sample']),(i+1,s['end_sample'])):
                if 0<=j<len(self.track.seg):
                    other=self.track.seg[j];r=min(650,dur//3,(other['end_sample']-other['start_sample'])//3)
                    gap=abs(n-bound)
                    k=ART[self.track.names[j]]
                    if r and gap<r and k!=art:
                        u=.5*(1-smooth(gap/r));weights=[[art,1-u],[k,u]];break
        return {'phone':p,'viseme':v,'art':art,'sample':n,'weights':weights}
    def portrait(self,t):
        state=self.sample(t);ws=state['weights'];im=self.keys[ws[0][0]]
        if len(ws)>1:im=Image.blend(im,self.keys[ws[1][0]],ws[1][1])
        return im,state
SHOT_LIST=[('front',0,1.5),('side',1.5,3.0),('rear',3.0,4.5),('pair',4.5,8.5),('prop',8.5,12.5),('hand',12.5,14.5),('emotion',14.5,18.5),('speech',18.5,DURATION)]
PAIR_STATES=['approach','hands_clasped','hug_contact','release_forearm']
PROP_STATES=['reach_table','held_at_chest','sip','return_to_table']
OWNERS=['table','hand','hand_at_mouth','table']
HAND_STATES=['open','curl','grip','release']
EMOTIONS=['cry','laugh','fear','startle']
def state_at(t):
    for name,start,end in SHOT_LIST:
        if start<=t<end:
            q=t-start
            if name in ('front','rear'):
                k=int(q/.25)%4
                return dict(scene=name,phase=q,key=k,view=name)
            if name=='side':
                phase=q/1.35%1
                k=bisect.bisect_right([.095,.245,.385,.5,.595,.745,.885],phase)
                return dict(scene=name,phase=q,key=k,view=name)
            if name=='pair':
                k=min(3,int(q));return dict(scene=name,phase=q,key=k,interaction=PAIR_STATES[k],contact=k in (1,2,3))
            if name=='prop':
                k=min(3,int(q));return dict(scene=name,phase=q,key=k,action=PROP_STATES[k],owner=OWNERS[k])
            if name=='hand':
                k=min(3,int(q/.5));return dict(scene=name,phase=q,key=k,hand=HAND_STATES[k])
            if name=='emotion':
                k=min(3,int(q));return dict(scene=name,phase=q,key=k,emotion=EMOTIONS[k])
            return dict(scene=name,phase=q,key=0)
    raise ValueError(t)
def apply_light(im,level=1.0):
    """Warm side-lit pigment. Preserve alpha/colors in translucent paint."""
    x=np.linspace(1.03,.91,im.width,dtype=np.float32)[None,:,None]
    rgb=np.asarray(im.convert('RGB'),dtype=np.float32)
    rgb=np.clip(rgb*x*np.array([1.035,1,.95],np.float32)*level,0,255).astype('uint8')
    out=Image.fromarray(rgb,'RGB').convert('RGBA');out.putalpha(im.getchannel('A'));return out
def animate_expression(im,emotion,t,center):
    """Subtle expression-specific follow-through around jaw and shoulders.
    Source facial state remains an independently painted emotion.
    """
    w,h=im.size
    onset=smooth(t/.15)
    if emotion=='laugh': jaw=1.8*math.sin(t*20)*onset; shoulder=2.5*math.sin(t*13)
    elif emotion=='cry':jaw=.8*math.sin(t*23)*onset;shoulder=1.3*math.sin(t*10)
    elif emotion=='fear':jaw=.65*math.sin(t*21);shoulder=.8*math.sin(t*15)
    else:jaw=2.2*math.exp(-t*6);shoulder=3.5*math.exp(-t*6)
    def pt(x,y):
        face=math.exp(-((x-center)/75)**2-((y-290)/42)**2)
        torso=math.exp(-((y-420)/95)**2)*math.sin(math.pi*x/w)**2
        return x,y-jaw*face-shoulder*torso
    xs=list(range(0,w,32))+[w];ys=list(range(0,h,32))+[h]
    mesh=[((x0,y0,x1,y1),pt(x0,y0)+pt(x0,y1)+pt(x1,y1)+pt(x1,y0)) for x0,x1 in zip(xs,xs[1:]) for y0,y1 in zip(ys,ys[1:])]
    return im.convert('RGBa').transform(im.size,Image.Transform.MESH,mesh,RES.BICUBIC).convert('RGBA')
def contact_shadow(scene,actor,pos,floor=None):
    x,y=pos; w,h=actor.size;floor=y+h if floor is None else floor
    # Flatten the actual silhouette onto the ground plane, diffuse cast shadow.
    sh=actor.getchannel('A').resize((max(1,int(w*.86)),max(3,int(h*.12))),RES.BILINEAR)
    sh=sh.point(lambda p:int(p*.17))
    rgba=Image.new('RGBA',sh.size,(48,39,34));rgba.putalpha(sh)
    layer=Image.new('RGBA',scene.size);layer.alpha_composite(rgba,(round(x+w*.16+22),round(floor-sh.height*.38)))
    d=ImageDraw.Draw(layer);d.ellipse((x+w*.20,floor-11,x+w*.75,floor+8),fill=(53,35,28,58))
    scene.alpha_composite(layer.filter(ImageFilter.GaussianBlur(9)))
class Engine:
    def __init__(self,speech=None):
        self.speech=speech if speech is not None else Speech()
        self.bg=ImageOps.fit(load('courtyard',(ROOT.parent/'hybrid-v10'/'assets',)).convert('RGB'),(W,H),method=RES.LANCZOS).convert('RGBA')
        self.bg_close=self.bg.transform((W,H),Image.Transform.EXTENT,(85,70,650,1074),RES.BICUBIC).filter(ImageFilter.GaussianBlur(4))
        self.views=[trim(i) for i in atlas('views',4)]
        self.pair_cells=atlas('interaction',2);self.prop_cells=atlas('prop',2)
        self.pair=[trim(i) for i in self.pair_cells]
        self.prop=[trim(i) for i in self.prop_cells]
        # Same-topology key transitions: actual shoulder, elbow, wrist,
        # hips, planted ankles and table/cup feature correspondences.
        mpair=[
          [(78,10),(90,29),(79,49),(72,75),(65,106),(70,132),(91,77),(96,102),(103,125),(80,102),(79,147),(74,182),(80,225),(97,237),(166,11),(151,30),(167,50),(173,77),(174,101),(165,132),(151,78),(145,102),(144,137),(166,106),(165,147),(163,182),(160,225),(147,237)],
          [(70,10),(84,29),(70,49),(66,72),(80,89),(98,103),(86,73),(95,95),(109,103),(70,105),(70,147),(69,181),(70,226),(92,237),(144,12),(129,30),(147,52),(152,74),(136,93),(113,102),(130,77),(122,92),(108,109),(144,105),(145,147),(144,182),(141,225),(126,237)]
        ]
        self.pair_pts=[np.array(p,float)*np.array([self.pair_cells[i].width/228.5,self.pair_cells[i].height/250]) for i,p in enumerate(mpair)]
        mprop=[
          [(69,7),(85,28),(70,46),(70,66),(95,87),(133,102),(67,90),(62,123),(63,143),(69,107),(68,147),(74,180),(75,226),(95,240),(154,111),(154,123),(121,124),(213,124),(122,135),(209,135),(126,220),(204,220),(123,237),(205,237)],
          [(72,7),(86,28),(74,46),(71,65),(93,77),(104,66),(77,91),(85,112),(86,134),(73,107),(73,147),(75,180),(74,226),(95,240),(103,56),(104,66),(114,124),(211,124),(114,135),(207,135),(118,220),(203,220),(116,237),(204,237)],
          [(68,8),(85,28),(72,46),(68,73),(94,72),(104,39),(69,97),(65,123),(65,142),(72,108),(73,146),(74,181),(76,226),(98,240),(106,30),(106,42),(118,124),(214,124),(119,135),(211,135),(122,220),(204,220),(120,237),(207,237)],
          [(72,8),(86,29),(73,46),(76,71),(102,88),(133,107),(70,94),(70,126),(71,143),(74,107),(74,147),(75,181),(76,226),(97,240),(147,111),(147,124),(110,124),(211,124),(111,135),(208,135),(116,220),(203,220),(113,237),(204,237)]
        ]
        self.prop_pts=[np.array(p,float)*np.array([self.prop_cells[i].width/228.5,self.prop_cells[i].height/250]) for i,p in enumerate(mprop)]
        self.hand_cells=atlas('hands',2)
        self.hands=[trim(i) for i in self.hand_cells]
        # Digit-tip, knuckle, palm and wrist landmarks in the painted keys.
        # Correspondence follows the anatomical digit even as it curls.
        hand_points=[
          [(42,226),(77,195),(103,170),(129,133),(113,92),(137,72),(147,36),(153,64),(171,46),(210,19),(181,71),(215,55),(245,37),(190,98),(220,81),(245,63),(183,125),(213,110),(231,95),(155,161),(90,226)],
          [(40,226),(73,194),(102,168),(124,132),(110,92),(142,82),(175,76),(151,62),(169,40),(184,36),(169,82),(190,61),(208,62),(178,103),(200,83),(211,95),(174,126),(196,110),(203,120),(150,163),(85,226)],
          [(42,225),(82,188),(106,166),(140,131),(118,85),(157,48),(197,29),(153,54),(180,38),(211,37),(172,77),(198,56),(218,58),(172,96),(201,83),(220,79),(168,121),(197,104),(210,104),(151,159),(90,226)],
          [(42,228),(73,198),(102,168),(125,132),(110,93),(138,67),(152,35),(155,66),(177,34),(212,20),(174,77),(213,49),(241,48),(184,97),(217,69),(240,73),(176,124),(207,105),(225,103),(150,166),(89,228)]
        ]
        self.hand_points=[np.array(pts,dtype=float)*np.array([self.hand_cells[i].width/260,self.hand_cells[i].height/250]) for i,pts in enumerate(hand_points)]
        self.emotions=atlas('emotion',2)
        self.side=atlas('natural-walk8-atlas',4,(ROOT.parent/'hybrid-v11'/'assets',ROOT.parent/'hybrid-v10'/'assets'))
        self.hips=[217,221,220,220,217,220,220,220]
        self.floor=[426,428,429,423,428,430,430,427];self.stance=[328,280,239,157,332,279,198,157]
        self.side_dist=[0]
        for i in range(7):self.side_dist.append(self.side_dist[-1]+max(0, self.stance[i]-self.hips[i]-(self.stance[i+1]-self.hips[i+1])) if i!=3 else self.side_dist[-1]+10)
        self.cycle=self.side_dist[-1]+8
    @lru_cache(maxsize=128)
    def body(self,name,k):
        if name=='front':return self.views[k]
        if name=='rear':return self.views[k+4]
        return getattr(self,name)[k]
    @lru_cache(maxsize=40)
    def hand_inbetween(self,a,b,step):
        return trim(single_painted_morph(self.hand_cells[a].convert('RGBa'),self.hand_cells[b].convert('RGBa'),self.hand_points[a],self.hand_points[b],step/8))
    @lru_cache(maxsize=40)
    def action_inbetween(self,kind,a,b,step):
        cells=getattr(self,kind+'_cells');pts=getattr(self,kind+'_pts')
        return trim(single_painted_morph(cells[a].convert('RGBa'),cells[b].convert('RGBa'),pts[a],pts[b],step/10))
    def frame(self,t):
        st=state_at(t) if t<DURATION else dict(scene='speech',phase=t-18.5,key=0)
        name=st['scene'];q=st['phase'];k=st['key'];scene=self.bg.copy()
        floor=None;cam=1.0;cx=360;cy=640;kind='body';sh=True
        if name in ('front','rear'):
            u=q/1.5; fac=1.47+.18*u if name=='front' else 1.65-.23*u
            floor=round((1055+54*u) if name=='front' else (1109-62*u))
            actor=self.body(name,k);scale=fac; x=360-actor.width*scale/2+3*math.sin(q*6)
            y=floor-actor.height*scale;kind='rear' if name=='rear' else 'body'
            cam=1.018+.012*smooth(u)
        elif name=='side':
            actor=self.side[k];scale=1.36
            dist=int(q/1.35)*self.cycle+self.side_dist[k];ideal=q/1.35*self.cycle
            root=250+dist*scale-ideal*scale*.73
            x=root-self.hips[k]*scale;y=1100-self.floor[k]*scale;floor=1100
            cam=1.015
            st['support_x']=round(x+self.stance[k]*scale,2)
        elif name=='pair':
            actor=self.body(name,k)
            if k==0:
                step=round(smooth(((q%1)-.42)/.58)*10)
                actor=self.action_inbetween('pair',0,1,step);st['inbetween']=step
            scale=1.12 if k!=2 else 1.22
            floor=1104;x=360-actor.width*scale/2;y=floor-actor.height*scale
            kind='pair';cam=1.015+.025*smooth(q%1)
        elif name=='prop':
            actor=self.body(name,k)
            if k==1:
                step=round(smooth(((q%1)-.35)/.65)*10)
                actor=self.action_inbetween('prop',1,2,step);st['inbetween']=step
            scale=1.08
            floor=1102;x=360-actor.width*scale/2;y=floor-actor.height*scale
            kind='prop';cam=1.025+.025*smooth(q%1)
        elif name=='hand':
            # Eight geometry-aware inbetweens per transition rather than a
            # simultaneous double image of the digits. Hold each end pose.
            if k<3:
                step=round(smooth(((q% .5)-.16)/.34)*8)
                actor=self.hand_inbetween(k,k+1,step)
                st['inbetween']=step
            else:actor=self.hands[k]
            scale=min(1.14,620/actor.width)
            # Close-up: frame the actual hand, wrist cropped at lower edge.
            scene=self.bg_close.copy();x=360-actor.width*scale/2;y=H-actor.height*scale+20
            kind='hand';sh=False;cam=1.03+.015*smooth(q/.5%1);cy=800
        elif name=='emotion':
            actor=self.emotions[k];scale=1.85;scene=self.bg_close.copy()
            # Keep same bindi center across four expression paintings.
            centers=[326,300,326,302]; x=360-centers[k]*scale
            actor=animate_expression(actor,EMOTIONS[k],q%1,centers[k])
            y=155+math.sin(q*math.pi*1.6)*1.6
            kind='portrait';sh=False;cam=1.035+.045*smooth(q%1)
        else:
            actor,sp=self.speech.portrait(t+.5/FPS);st.update(sp)
            scale=2.67;scene=self.bg_close.copy();x=360-227*scale;y=110
            kind='portrait';sh=False;cam=1.035+.035*smooth(q/2.7)
        actor=secondary(actor,q,kind)
        actor=resize(actor,(round(actor.width*scale),round(actor.height*scale)))
        actor=apply_light(actor,1.015 if name in ('emotion','speech') else 1.0)
        pos=(round(x),round(y))
        if sh:contact_shadow(scene,actor,pos,floor)
        scene.alpha_composite(actor,pos)
        # Camera move applies to entire staged scene, not separate sliding
        # character layers. Whole-picture dip at two major scene boundaries only.
        hw=W/(2*cam);hh=H/(2*cam)
        cx=max(hw,min(W-hw,cx));cy=max(hh,min(H-hh,cy))
        scene=scene.transform((W,H),Image.Transform.EXTENT,(cx-hw,cy-hh,cx+hw,cy+hh),RES.BICUBIC)
        dip=1.
        for boundary in (8.5,14.5):
            if abs(t-boundary)<.11:dip=min(dip,.38+.62*smooth(abs(t-boundary)/.11))
        if dip<1:scene=Image.blend(Image.new('RGBA',(W,H),(25,19,17,255)),scene,dip)
        st.update(camera_zoom=round(cam,4),shadow=sh,light='warm_side_key',transition='dip' if dip<1 else 'cut_or_hold',actor_position=pos)
        return scene.convert('RGB'),st
def make_audio(path,speech):
    n=round(DURATION*SR);t=np.arange(n)/SR
    # Original quiet harmonic bed, not borrowed music. Gentle tone changes
    # support the test; speech remains the dominant foreground sound.
    env=np.minimum(1,t/.35)*np.minimum(1,(DURATION-t)/.4)
    bed=(np.sin(2*np.pi*130.81*t)+.38*np.sin(2*np.pi*196*t)+.25*np.sin(2*np.pi*261.62*t))*0.019*env
    bed*=.78+.22*np.sin(2*np.pi*.37*t)**2
    duck=(t>SPEECH_START-.1)&(t<SPEECH_START+speech.total/SR+.15);bed[duck]*=.27
    rng=np.random.default_rng(42)
    def hit(at,strength=.045,freq=85,length=.13):
        a=int(at*SR);b=min(n,a+round(length*SR));tt=np.arange(b-a)/SR
        bed[a:b]+=strength*(np.sin(2*np.pi*freq*tt)+.23*rng.normal(size=b-a))*np.exp(-tt*30)*np.minimum(tt/.006,1)
    for at in np.arange(.12,4.49,.5):hit(at)
    hit(5.5,.017,120);hit(6.5,.023,100);hit(9.5,.037,450);hit(11.5,.055,380)
    a=round(SPEECH_START*SR);bed[a:a+speech.total]+=speech.pcm*.90
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR)
        f.writeframes((np.clip(bed,-.98,.98)*32767).astype('<i2').tobytes())
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);ap.add_argument('--preview',action='store_true');args=ap.parse_args()
    args.out.mkdir(exist_ok=True,parents=True);e=Engine()
    if args.preview:
        times=[.12,1.02,1.8,2.5,3.2,4.2,4.95,5.95,6.95,7.95,8.95,9.95,10.95,11.95,12.75,13.25,13.75,14.25,14.95,15.95,16.95,17.95,18.7,18.95,19.1,19.2,19.8,20.05,20.4]
        sheet=Image.new('RGB',(150*6,290*5),'#d6c7b5');d=ImageDraw.Draw(sheet)
        for i,t in enumerate(times):
            im,st=e.frame(t);im.save(args.out/f'{i:02d}.jpg',quality=90)
            x=i%6*150;y=i//6*290;sheet.paste(im.resize((150,266)),(x,y));d.text((x+4,y+267),f'{t:.2f} {st["scene"]}',fill='black')
        sheet.save(args.out/'contact.jpg',quality=85);return
    audio=args.out/'qa-audio.wav';make_audio(audio,e.speech)
    out=args.out/'Natural-Watercolor-V12-Interaction-QA.mp4';trace=[]
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(audio),'-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',str(out)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as ff:
        for i in range(round(DURATION*FPS)):
            im,st=e.frame(i/FPS);st['frame']=i;st['time']=round(i/FPS,6);trace.append(st);ff.stdin.write(im.tobytes())
            if i%60==0: print(f'{i}/{round(DURATION*FPS)}',flush=True)
        ff.stdin.close()
        if ff.wait():raise RuntimeError('ffmpeg failed')
    (args.out/'trace.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2))
    print(out,flush=True)
if __name__=='__main__':main()
