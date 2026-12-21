#!/usr/bin/env python3
"""V11 original painted animation keys, alpha-aware landmark inbetweening.
No rigid cutout limbs, no neutral-smile stretch used for emotion.
"""
from pathlib import Path
import math, json, argparse, subprocess
from functools import lru_cache
import numpy as np
from scipy.spatial import Delaunay
from scipy.ndimage import distance_transform_edt
from PIL import Image,ImageDraw,ImageFilter
ROOT=Path(__file__).resolve().parent
W,H,FPS=720,1280,30
DUR=11.2
WALK_END=2.2
FACE_START=7.4
def load_asset(name):
    for directory in (ROOT/'assets',ROOT.parent/'hybrid-v10'/'assets'):
        for ext in ('.png','.webp'):
            p=directory/(name+ext)
            if p.is_file():return Image.open(p)
    raise FileNotFoundError(name)
def cover(im):
    w,h=im.size;ratio=W/H
    if w/h>ratio:
        nw=h*ratio;return im.crop((round((w-nw)/2),0,round((w+nw)/2),h))
    nh=w/ratio;return im.crop((0,round((h-nh)/2),w,round((h+nh)/2)))

def smooth(x):
    x=float(np.clip(x,0,1));return x*x*(3-2*x)
def atlas(name,cols=2):
    im=load_asset('natural-'+name+'-atlas').convert('RGBA')
    w,h=im.size;cw,ch=w//cols,h//2
    return [im.crop((i%cols*cw,i//cols*ch,i%cols*cw+cw,i//cols*ch+ch)) for i in range(cols*2)]
def anchor(img,points,shift,size):
    out=Image.new('RGBA',size);out.alpha_composite(img,tuple(int(x) for x in shift))
    return out.convert('RGBa'),np.asarray(points,np.float64)+np.asarray(shift)
# Near/far chains are authored in the actual side-view painted sitting drawings.
SIT_COMMON=[
[(286,12),(235,55),(320,30),(316,65),(332,82),(311,107),(292,139),(253,166),(340,164),(252,267),(264,336),(275,397),(349,270),(369,336),(382,395),(240,281),(349,277),(289,330),(209,464),(291,482),(372,469)],
[(282,43),(234,88),(319,65),(323,96),(338,116),(308,136),(281,158),(243,188),(316,186),(210,282),(262,348),(293,400),(288,286),(327,342),(352,395),(164,307),(280,293),(204,366),(158,460),(237,479),(336,441)],
[(323,42),(277,90),(358,66),(355,97),(371,115),(339,137),(317,158),(278,190),(346,189),(233,280),(306,355),(354,398),(312,288),(354,351),(398,391),(190,310),(317,294),(234,368),(214,449),(295,460),(403,397)],
[(237,55),(190,104),(274,76),(275,109),(288,126),(265,154),(245,181),(205,217),(270,206),(198,324),(278,361),(337,385),(276,320),(322,349),(373,375),(164,340),(271,312),(210,398),(172,444),(259,453),(396,402)]]
SIT_LEGS=[
[[(234,531),(269,532),(246,606),(232,641),(309,645),(270,647)],[(300,527),(333,523),(319,600),(299,634),(382,636),(339,638)]],
[[(235,512),(274,512),(221,597),(200,639),(281,643),(242,640)],[(290,503),(315,501),(271,590),(253,631),(335,633),(295,635)]],
[[(302,489),(335,486),(288,582),(270,617),(356,624),(311,624)],[(351,480),(384,477),(340,574),(324,611),(409,614),(365,618)]],
[[(300,486),(335,483),(309,582),(293,619),(382,624),(336,625)],[(359,478),(387,475),(353,575),(334,613),(419,616),(378,617)]]]
SIT_FOOT=[(270,647),(242,640),(311,624),(336,625)]
# Detailed actual face key landmarks, same artist design, not warped fake emotion.
FACE_POINTS=[
[(310,18),(185,115),(447,123),(324,162),(274,168),(368,166),(248,190),(280,192),(309,191),(340,191),(370,191),(400,190),(324,228),(294,271),(324,275),(355,269),(324,324),(255,280),(392,279),(267,365),(384,365),(200,430),(440,414),(112,469),(506,465),(220,605),(315,500),(323,630)],
[(289,18),(164,116),(427,123),(300,162),(253,169),(348,166),(229,190),(256,191),(285,191),(317,189),(348,190),(379,188),(300,223),(265,263),(302,272),(340,261),(303,321),(232,276),(370,276),(245,365),(363,365),(180,430),(418,414),(92,469),(486,465),(198,605),(295,500),(302,630)],
[(313,18),(190,116),(454,125),(327,159),(274,176),(371,174),(250,196),(283,195),(311,193),(342,195),(374,194),(401,194),(329,229),(300,275),(330,279),(361,273),(330,324),(260,280),(398,280),(272,364),(390,363),(205,429),(445,414),(115,469),(511,465),(224,605),(320,500),(328,630)],
[(290,17),(164,116),(430,125),(302,173),(248,182),(346,179),(228,209),(259,211),(285,205),(318,205),(348,209),(378,205),(301,240),(274,287),(305,289),(335,285),(305,334),(233,290),(375,289),(246,368),(365,368),(180,432),(421,413),(93,470),(487,467),(201,606),(297,501),(304,630)]]
def points_for(common,chains,order=(0,1)):
    return common+chains[order[0]]+chains[order[1]]
def corner_points(size):
    w,h=size;return np.asarray([(0,0),(w//2,0),(w-1,0),(0,h//2),(w-1,h//2),(0,h-1),(w//2,h-1),(w-1,h-1)],float)
def morph(a,b,pa,pb,u):
    """Triangular inverse sampling in premultiplied alpha, geometry matched first.
    A single alpha-correct blend avoids rigid segment seams."""
    if u<=0:return a.convert('RGBA')
    if u>=1:return b.convert('RGBA')
    w,h=a.size
    qa=np.vstack([pa,corner_points((w,h))]);qb=np.vstack([pb,corner_points((w,h))]);dst=qa*(1-u)+qb*u
    # Dynamic topology avoids inverted target triangles as the swing leg crosses.
    tri=Delaunay(dst,qhull_options='QJ').simplices
    aa=Image.new('RGBa',(w,h));bb=Image.new('RGBa',(w,h))
    for ids in tri:
        dp=dst[ids];x0=max(0,math.floor(dp[:,0].min()));y0=max(0,math.floor(dp[:,1].min()))
        x1=min(w,math.ceil(dp[:,0].max())+1);y1=min(h,math.ceil(dp[:,1].max())+1)
        if x1<=x0 or y1<=y0:continue
        m=np.column_stack((dp-np.array([x0,y0]),np.ones(3)))
        if abs(np.linalg.det(m))<.01:continue
        mask=Image.new('L',(x1-x0,y1-y0));ImageDraw.Draw(mask).polygon([tuple(v-(x0,y0)) for v in dp],fill=255)
        for source,coords,canvas in ((a,qa,aa),(b,qb,bb)):
            c=np.linalg.solve(m,coords[ids]).T.ravel()
            patch=source.transform(mask.size,Image.Transform.AFFINE,tuple(c),Image.Resampling.BICUBIC)
            canvas.paste(patch,(x0,y0),mask)
    # Blend a single signed-distance silhouette, not two translucent sprite
    # outlines. Preserve opacity inside the common shape and normalize color.
    A=np.asarray(aa,dtype=np.float32);B=np.asarray(bb,dtype=np.float32)
    ma=A[:,:,3]>128;mb=B[:,:,3]>128
    da=distance_transform_edt(ma)-distance_transform_edt(~ma)
    db=distance_transform_edt(mb)-distance_transform_edt(~mb)
    D=da*(1-u)+db*u
    alpha=np.clip((D+.7)/1.4,0,1)*255
    mix=A*(1-u)+B*u
    rgb=np.divide(mix[:,:,:3]*255,mix[:,:,3,None],out=np.zeros_like(mix[:,:,:3]),where=mix[:,:,3,None]>.01)
    return Image.fromarray(np.dstack([np.clip(rgb,0,255),alpha]).astype(np.uint8),'RGBA')
class Engine:
    def __init__(self):
        self.sit=[];self.face=[]
        for i,im in enumerate(atlas('sit')):
            foot=SIT_FOOT[i];sh=(390-foot[0],660-foot[1])
            self.sit.append(anchor(im,points_for(SIT_COMMON[i],SIT_LEGS[i]),sh,(700,700)))
        for i,im in enumerate(atlas('face')):
            p=FACE_POINTS[i][3];self.face.append(anchor(im,FACE_POINTS[i],(350-p[0],180-p[1]),(700,700)))
        self.bg=cover(load_asset('courtyard').convert('RGB')).resize((W,H),Image.Resampling.LANCZOS).convert('RGBA')
        self.wide=load_asset('courtyard').convert('RGBA').resize((1120,H),Image.Resampling.LANCZOS)
        # Eight freshly painted whole-body keys. No morph across crossing legs;
        # infer each planted sole from the artist's drawn contact positions.
        # Horizontal coordinates in native 443x443 cells, normalized about hip.
        self.walk8=[]
        hips=[217,221,220,220,217,220,220,220]
        floor=[426,428,429,423,428,430,430,427]
        stance=[328,280,239,157,332,279,198,157]
        for i,im in enumerate(atlas('walk8',4)):
            dx=280-hips[i];dy=450-floor[i]
            out=Image.new('RGBA',(560,480));out.alpha_composite(im,(dx,dy))
            self.walk8.append((out,stance[i]+dx))
        # At the two double-contact keys switch to the new supporting foot
        # without resetting root. Root advances smoothly only at drawings.
        self.walk8_dist=[0.]
        for i in range(7):
            delta=self.walk8[i][1]-self.walk8[i+1][1]
            if i==3:delta=10.
            self.walk8_dist.append(self.walk8_dist[-1]+max(0.,delta))
        self.walk8_cycle=self.walk8_dist[-1]+8.
    @lru_cache(maxsize=100)
    def sit_key(self,i,k):
        a,pa=self.sit[i];b,pb=self.sit[i+1];return morph(a,b,pa,pb,k/18)
    @lru_cache(maxsize=100)
    def face_key(self,i,j,k):
        a,pa=self.face[i];b,pb=self.face[j];return morph(a,b,pa,pb,k/18)
    def walk_placement(self,t):
        period=1.35;cycle=int(t/period);phase=t/period-cycle
        bounds=(0,.095,.245,.385,.5,.595,.745,.885,1)
        i=next((j for j in range(8) if bounds[j]<=phase<bounds[j+1]),7)
        dist=cycle*self.walk8_cycle+self.walk8_dist[i];scale=1.30
        ideal=t/period*self.walk8_cycle;pan=min(400,ideal*scale*.76)
        rootx=179+dist*scale-pan
        pos=(round(rootx-280*scale),round(1110-450*scale))
        return i,rootx,pan,scale,pos
    def sit_state(self,t):
        # Anticipation, deceleration at seat contact, settle, reverse to stand.
        if t<.5:seq=0
        elif t<2.3:seq=3*smooth((t-.5)/1.8)
        elif t<3.35:seq=3
        elif t<5:seq=3*(1-smooth((t-3.35)/1.65))
        else:seq=0
        return min(2,int(seq)),round((seq-min(2,int(seq)))*18)
    def frame(self,t):
        scene=self.bg.copy()
        if t<WALK_END:
            # Traditional hand-drawn timing: eight complete poses per cycle,
            # never double-expose legs. Camera follows the same stage coordinate.
            i,rootx,pan,scale,pos=self.walk_placement(t)
            char=self.walk8[i][0]
            scene=self.wide.crop((round(pan),0,round(pan)+W,H))
            # Keep each drawing visually opaque; no ghost silhouettes.
            d=ImageDraw.Draw(scene,'RGBA');shadow=Image.new('RGBA',(W,H));sd=ImageDraw.Draw(shadow)
            sx=pos[0]+self.walk8[i][1]*scale
            sd.ellipse((sx-60,1100,sx+60,1120),fill=(56,35,19,72));scene.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(8)))
        elif t<FACE_START:
            i,k=self.sit_state(t-WALK_END);char=self.sit_key(i,k);scale=1.03
            pos=(round(415-390*scale),round(1109-660*scale))
            # Stable bench aligned to final painted pelvis, not floating in front.
            bench=Image.new('RGBA',(W,H));d=ImageDraw.Draw(bench)
            bx=pos[0]+175*scale;by=pos[1]+471*scale
            d.polygon([(bx+12,by+7),(bx+31,by+7),(bx+19,1108),(bx+4,1108)],fill=(94,65,44,255))
            d.polygon([(bx+172,by+7),(bx+190,by+7),(bx+199,1108),(bx+183,1108)],fill=(96,63,40,255))
            d.rounded_rectangle((bx-12,by-8,bx+217,by+14),radius=6,fill=(131,89,56,255))
            d.line((bx-5,by-5,bx+210,by-5),fill=(185,135,86),width=4)
            scene.alpha_composite(bench)
        else:
            s=t-FACE_START
            # Hold each key moment, ease facial transitions, no excessive rapid changes.
            seq=[(0,.0),(0,.40),(1,1.18),(1,1.65),(2,2.42),(2,2.84),(3,3.53),(3,3.8)]
            a,j,u=3,3,1
            for (a0,t0),(a1,t1) in zip(seq,seq[1:]):
                if t0<=s<=t1:a,j,u=a0,a1,smooth((s-t0)/(t1-t0));break
            char=self.face_key(a,j,round(u*18));scale=1.92
            scene=self.bg.transform((W,H),Image.Transform.EXTENT,(100,110,620,1035),Image.Resampling.BICUBIC)
            # Closer portrait framing, stable head position. Art has actual expression.
            pos=(round(360-350*scale),round(444-180*scale))
        char=char.convert('RGBa').resize((round(char.width*scale),round(char.height*scale)),Image.Resampling.LANCZOS).convert('RGBA')
        scene.alpha_composite(char,pos)
        return scene.convert('RGB')
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);ap.add_argument('--preview',action='store_true');args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True);e=Engine()
    print('walking pose displacement',e.walk8_dist,flush=True)
    if args.preview:
        ts=[.02,.15,.32,.48,.66,.82,1.00,1.20,1.65,2.15,2.4,3.0,3.6,4.45,5.8,6.7,7.6,8.4,9.2,9.9,10.7]
        sheet=Image.new('RGB',(180*5,344*5),'#eee4d1');d=ImageDraw.Draw(sheet)
        for q,t in enumerate(ts):
            im=e.frame(t);im.save(args.out/f'{q:02}.png');x=q%5*180;y=q//5*344;sheet.paste(im.resize((180,320)),(x,y));d.text((x+3,y+320),f'{t:.2f}s',fill='black')
        sheet.save(args.out/'contact.jpg',quality=95);return
    target=args.out/'Natural-Watercolor-V11-Movement-QA.mp4'
    with subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(target)],stdin=subprocess.PIPE) as ff:
        for i in range(round(DUR*FPS)):
            ff.stdin.write(e.frame(i/FPS).tobytes())
            if i%60==0:print(i,flush=True)
        ff.stdin.close()
        if ff.wait():raise RuntimeError('video encoding failed')
    print(target,flush=True)
if __name__=='__main__':main()
