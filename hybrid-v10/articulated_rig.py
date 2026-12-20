#!/usr/bin/env python3
"""CPU-only painterly 2-D cutout rig. All visible character texture is original RGBA art."""
import argparse, json, math, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from render_motion_test import cover, mesh_image, ease, smooth, gauss, load_asset
ROOT = Path(__file__).resolve().parent
W,H,FPS,DURATION = 720,1280,30,15
R=math.radians
def add(a,b):return (a[0]+b[0],a[1]+b[1])
def sub(a,b):return (a[0]-b[0],a[1]-b[1])
def mul(a,k):return (a[0]*k,a[1]*k)
def lerp(a,b,u):return add(mul(a,1-u),mul(b,u))
def rot(a,theta):
    c,s=math.cos(theta),math.sin(theta);return (a[0]*c-a[1]*s,a[0]*s+a[1]*c)
def norm(a):return math.hypot(*a)
def ik(a,b,l1,l2,bend):
    delta=sub(b,a); d=max(1e-6,norm(delta));u=mul(delta,1/d)
    reach=min(l1+l2-.0001,max(abs(l1-l2)+.0001,d))
    end=add(a,mul(u,reach));x=(l1*l1-l2*l2+reach*reach)/(2*reach)
    y=math.sqrt(max(0,l1*l1-x*x)); p=add(add(a,mul(u,x)),mul((-u[1],u[0]),bend*y))
    return p,end

def gait(t,run,side):
    period=.76 if run else 1.18; speed=215 if run else 122
    duty=.40 if run else .62; offset=0 if side==-1 else .5
    q=t/period+offset; i=math.floor(q); u=q-i
    center=512+speed*((i-offset)*period-1.5)+speed*period*duty/2
    x=center+side*94; y=1432
    contact=u<duty
    if not contact:
        p=(u-duty)/(1-duty)
        x+=speed*period*ease(p);y-=(105 if run else 52)*math.sin(math.pi*p)**1.5
    return (x,y),contact

def pose(t):
    shot=int(min(t,14.999)//3); s=t-shot*3
    root=(512,810); lean=0; seat=0
    if shot in (0,1):
        run=shot==1; speed=215 if run else 122; period=.76 if run else 1.18
        root=(512+speed*(s-1.5),810-(29 if run else 10)*math.sin(math.tau*s/period)**2)
        lean=R(8 if run else 3)
        feet=[gait(s,run,i) for i in (-1,1)]
        # Lower pelvis only as needed to preserve exact leg reach, feet remain anchored.
        maxreach=625
        root=(root[0],max(root[1],max(f[0][1]-math.sqrt(max(0,maxreach**2-(f[0][0]-(root[0]+i*84))**2)) for i,f in zip((-1,1),feet))))
    elif shot==2:
        seat=ease(min(s/.93,(3-s)/.93,1));root=(512-50*seat,810+238*seat)
        lean=R(-7*seat+12*math.sin(math.pi*seat))
        feet=[((375,1432),True),((643,1432),True)]
    else:
        root=(512+5*math.sin(s*2.1),810+2*math.sin(s*2.4))
        feet=[((375,1432),True),((643,1432),True)]
        lean=R(2*math.sin(s*2))
    # Correct pelvis height against the rotated hips for all contact states.
    # This ensures the IK solver never silently shortens a planted step.
    l1=318*(1-.56*seat);l2=312*(1-.12*seat)
    min_y=root[1]
    for side,(foot,contact) in zip((-1,1),feet):
        hx,hy=rot((side*84,0),lean)
        dx=foot[0]-root[0]-hx
        min_y=max(min_y,foot[1]-hy-math.sqrt(max(0,(l1+l2-.2)**2-dx*dx)))
    root=(root[0],min_y)
    def body(p):return add(root,rot(sub(p,(512,810)),lean))
    legs=[];arms=[]
    for side,f in zip((-1,1),feet):
        hip=body((512+side*84,810));l1=318*(1-.56*seat);l2=312*(1-.12*seat);knee,ank=ik(hip,f[0],l1,l2,-1 if shot<=1 or side==1 else 1)
        legs.append(dict(side=side,hip=hip,knee=knee,ankle=ank,target=f[0],contact=f[1],lengths=(l1,l2)))
        sh=body((380 if side==-1 else 645,321))
        if shot in (0,1):
            q=math.tau*s/(.76 if shot==1 else 1.18)+(math.pi if side==1 else 0)
            # Running elbow folds more than walking; arm phase opposes feet.
            target=add(sh,(side*(95 if shot==1 else 150)+(45 if shot==1 else 68)*math.cos(q), (335+33*math.sin(q)) if shot==1 else 403+18*math.sin(q)))
        elif shot==2:
            relaxed=add(sh,(side*160,410));thigh=legs[-1]['knee']
            target=lerp(relaxed,add(thigh,(side*24,-106)),seat)
        elif shot==3 and side==1:
            wave=ease(s/.45)*ease((3-s)/.5)
            target=lerp(add(sh,(185,400)),add(sh,(225+30*math.sin(s*11),-107+12*math.cos(s*9))),wave)
        elif shot==3:
            target=add(sh,(-179+43*math.sin(s*2),394))
        else:
            target=add(sh,(side*181,407))
        al1,al2=(210,190) if shot==1 else (234,215)
        el,wr=ik(sh,target,al1,al2,side if shot==3 and side==1 else -side)
        direction=sub(wr,el); length=norm(direction)
        hand=add(wr,mul(direction,120/length))
        if shot==3 and side==1:
            wave=ease(s/.45)*ease((3-s)/.5)
            hand=add(wr,rot(mul(direction,120/length),R(19*wave*math.sin(s*11+.7))))
        arms.append(dict(side=side,shoulder=sh,elbow=el,wrist=wr,hand=hand,target=target,lengths=(al1,al2)))
    return dict(shot=shot,s=s,root=root,lean=lean,seat=seat,legs=legs,arms=arms)

def part(im,poly):
    mask=Image.new('L',im.size);ImageDraw.Draw(mask).polygon(poly,fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(1.3))
    out=im.copy();out.putalpha(ImageChops.multiply(im.getchannel('A'),mask))
    return out.convert('RGBa')
def flip(poly):return [(1024-x,y) for x,y in poly]
def split_art(im):
    # Overlap the shoulder, knee and wrist so rotations don't reveal cut gaps.
    torso=[(300,0),(724,0),(724,278),(654,292),(635,346),(629,405),(620,458),(615,520),(626,583),(647,677),(673,816),(704,1062),(305,1062),(315,914),(337,764),(362,649),(395,543),(399,479),(395,405),(380,350),(378,302),(300,278)]
    # Source arm silhouette as calibrated from the painted A-pose.
    arm=[(378,283),(406,300),(412,350),(398,430),(374,480),(336,548),(283,630),(220,738),(213,816),(193,868),(132,876),(119,777),(158,710),(209,626),(258,540),(281,475),(303,407),(319,353),(343,310)]
    parts={'torso':part(im,torso)}
    for side in (-1,1):
        poly=arm if side==-1 else flip(arm)
        whole=part(im,poly).convert('RGBA');parts[side,'arm']=whole.convert('RGBa')
        for name,y0,y1 in [('upper',280,573),('fore',505,753),('hand',690,880)]:
            p=whole.copy(); m=Image.new('L',im.size);ImageDraw.Draw(m).rectangle((0,y0,1024,y1),fill=255)
            m=m.filter(ImageFilter.GaussianBlur(2));p.putalpha(ImageChops.multiply(p.getchannel('A'),m))
            parts[side,name]=p.convert('RGBa')
        # Trouser material drawn from actual painted trousers; thigh source is
        # intentionally the upper exposed portion, not nonexistent hidden art.
        x0,x1=(330,478) if side==-1 else (544,687)
        parts[side,'leg']=part(im,[(x0,1052),(x1,1052),(x1,1536),(x0,1536)])
        for name,y0,y1 in [('thigh',1052,1168),('shin',1125,1447),('foot',1370,1536)]:
            parts[side,name]=part(im,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)])
    return parts

def composite(canvas,im,srca,srcb,dsta,dstb,width_scale=1):
    # forward affine from source bone to destination bone, preserving width.
    sd=sub(srcb,srca);dd=sub(dstb,dsta); sl=norm(sd);dl=norm(dd)
    u=np.array(sd)/sl;v=np.array((-u[1],u[0]));p=np.array(dd)/dl;q=np.array((-p[1],p[0]))
    M=np.outer(p,u)*(dl/sl)+np.outer(q,v)*width_scale
    shift=np.array(dsta)-M@np.array(srca)
    bbox=im.getbbox()
    if not bbox:return
    pts=[M@np.array((x,y))+shift for x in (bbox[0],bbox[2]) for y in (bbox[1],bbox[3])]
    x0=max(0,math.floor(min(p[0] for p in pts)-2));x1=min(canvas.width,math.ceil(max(p[0] for p in pts)+2))
    y0=max(0,math.floor(min(p[1] for p in pts)-2));y1=min(canvas.height,math.ceil(max(p[1] for p in pts)+2))
    if x1<=x0 or y1<=y0:return
    inv=np.linalg.inv(M); offset=inv@(np.array((x0,y0))-shift)
    coeff=(*inv[0],offset[0],*inv[1],offset[1])
    # Pillow expects (m00,m01,offset0,m10,m11,offset1).
    tile=im.transform((x1-x0,y1-y0),Image.Transform.AFFINE,coeff,Image.Resampling.BICUBIC).convert('RGBA')
    canvas.alpha_composite(tile,(x0,y0))


def skin(canvas,im,source,dest,source_width,dest_scale):
    # Each ring is shared by the adjacent bones. Two triangles per interval
    # give one continuous material surface rather than overlapping rigid cuts.
    def ring(points,i,width,source=False):
        pt=np.array(points[i],dtype=float)
        if source:
            normal=np.array([1.,0.])
        else:
            a=np.array(points[max(0,i-1)]);b=np.array(points[min(len(points)-1,i+1)])
            d=b-a; d/=max(np.linalg.norm(d),1e-8);normal=np.array([-d[1],d[0]])
            # Source rings are left-to-right, normal is rightward at downward rest.
            normal=-normal
        return [pt-normal*width,pt+normal*width]
    sr=[ring(source,i,w,True) for i,w in enumerate(source_width)]
    dr=[ring(dest,i,w*dest_scale) for i,w in enumerate(source_width)]
    allp=np.array(dr).reshape(-1,2); x0=max(0,int(np.floor(allp[:,0].min()))-2);y0=max(0,int(np.floor(allp[:,1].min()))-2)
    x1=min(canvas.width,int(np.ceil(allp[:,0].max()))+2);y1=min(canvas.height,int(np.ceil(allp[:,1].max()))+2)
    if x1<=x0 or y1<=y0:return
    local=Image.new('RGBa',(x1-x0,y1-y0))
    for i in range(len(sr)-1):
        for inds in ((0,1,2),(1,3,2)):
            ss=np.array(sr[i]+sr[i+1])[list(inds)];dd=np.array(dr[i]+dr[i+1])[list(inds)]-np.array([x0,y0])
            mat=np.column_stack((dd,np.ones(3)))
            if abs(np.linalg.det(mat))<.00001:continue
            coeff=np.linalg.solve(mat,ss).T.ravel()
            xl=max(0,math.floor(dd[:,0].min()));yt=max(0,math.floor(dd[:,1].min()))
            xr=min(local.width,math.ceil(dd[:,0].max())+1);yb=min(local.height,math.ceil(dd[:,1].max())+1)
            if xr<=xl or yb<=yt:continue
            c=coeff.copy();c[2]+=c[0]*xl+c[1]*yt;c[5]+=c[3]*xl+c[4]*yt
            tile=im.transform((xr-xl,yb-yt),Image.Transform.AFFINE,tuple(c),Image.Resampling.BICUBIC)
            mask=Image.new('L',tile.size);ImageDraw.Draw(mask).polygon([tuple(v-(xl,yt)) for v in dd],fill=255)
            local.paste(tile,(xl,yt),mask)
    canvas.alpha_composite(local.convert('RGBA'),(x0,y0))

def joint_path(a,b,c,d,params):
    out=[]
    for j,u in params:
        pair=((a,b),(b,c),(c,d))[j];out.append(lerp(*pair,u))
    return out

def facial(im,t):
    # Texture-only localized micro-expression, same identity. No puppet mouth.
    s=t-12; happy=ease((s-.8)/.55)*(1-ease((s-1.9)/.5)); worried=ease((s-1.9)/.55)
    b=max(math.exp(-((s-c)/.075)**2) for c in (.42,2.65))
    box=(443,86,581,221); patch=im.crop(box);w,h=patch.size
    def fn(x,y):
        xx=x+box[0];yy=y+box[1];dx=dy=0.
        for cx,cy in ((483,135),(548,135)):
            # Eye compresses toward lids. Inverse mapping expands the eye area.
            delta=yy-cy; aperture=1-.90*b
            if abs(delta)<13:dy+=(math.copysign(min(13,abs(delta)/max(.1,aperture)),delta)-delta)*gauss(xx,yy,cx,cy,13,10)
            dy+=(-5.0*worried+1.9*happy)*gauss(xx,yy,cx,cy-19,16,6)
        for cx in (488,536):
            dy+=(4.6*happy-4.8*worried)*gauss(xx,yy,cx,188,7.5,7.5)
        f=min(smooth(0,9,x),smooth(0,9,w-x),smooth(0,8,y),smooth(0,8,h-y))
        return x+dx*f,y+dy*f
    out=im.copy()
    xs=sorted(set([0,w,*range(0,w,3)]));ys=sorted(set([0,h,*range(0,h,2)]))
    out.paste(mesh_image(patch,xs,ys,fn),box[:2]);return out

class Renderer:
    def __init__(self):
        self.art=load_asset('articulated-character').convert('RGBA')
        self.parts=split_art(self.art)
        self.bg=cover(load_asset('courtyard').convert('RGB')).resize((W,H),Image.Resampling.LANCZOS)
    def frame(self,t,face_override=None):
        p=pose(t);shot=p['shot'];s=p['s'];root=p['root'];lean=p['lean']
        zoom=(3.9 if face_override is not None else 2.85) if shot==4 else (1.06 if shot==2 else 1.0)
        # Camera tracks part of locomotion, but stage feet remain fixed.
        cx=360+(root[0]-512)*.20 if shot<=1 else 360
        cy=285 if shot==4 else 640
        cw,ch=W/zoom,H/zoom
        l=max(0,min(W-cw,cx-cw/2));top=max(0,min(H-ch,cy-ch/2))
        scene=self.bg.transform((W,H),Image.Transform.EXTENT,(l,top,l+cw,top+ch),Image.Resampling.BICUBIC).convert('RGBA')
        size=.52 if shot==1 else .62;scale=size*zoom
        def screen(pt):return ((360+(pt[0]-512)*size-l)*zoom,(1110+(pt[1]-1508)*size-top)*zoom)
        def draw(key,a,b,c,d,ws=1,im=None):
            composite(scene,self.parts[key] if im is None else im,a,b,screen(c),screen(d),ws*scale)
        # Ground shadows are attached to feet, not to pelvis.
        layer=Image.new('RGBA',(W,H));d=ImageDraw.Draw(layer)
        for leg in p['legs']:
            x,y=screen(add(leg['ankle'],(0,77)));r=36*zoom
            d.ellipse((x-r,y-9*zoom,x+r,y+9*zoom),fill=(54,34,19,82 if leg['contact'] else 28))
        scene.alpha_composite(layer.filter(ImageFilter.GaussianBlur(6*zoom)))
        if shot==2:
            # Bench behind body; seat is aligned with the descending pelvis.
            b=ImageDraw.Draw(scene);x,y=screen((453,1105));k=scale
            for ox in (-131,110):b.polygon([(x+ox*k,y),(x+(ox+22)*k,y),(x+(ox+22)*k,y+385*k),(x+ox*k,y+385*k)],fill=(100,69,43,255))
            b.rounded_rectangle((x-180*k,y-21*k,x+184*k,y+19*k),radius=7*k,fill=(143,105,67,255))
        for leg in p['legs']:
            i=leg['side'];hip,knee,ank=leg['hip'],leg['knee'],leg['ankle']
            toe=add(ank,((-16 if i==-1 else 20),76))
            # Smooth continuous mesh from sampled trousers through the ankle and foot.
            ys=[1052,1090,1151,1195,1300,1365,1432,1480,1532]
            xs=([414,407,395,385,376,372,375,363,367] if i==-1 else [600,612,625,637,644,645,639,650,658])
            source=list(zip(xs,ys))
            params=[(0,0),(0,.38),(0,1),(1,.16),(1,.53),(1,.76),(1,1),(2,.63),(2,1.32)]
            dest=joint_path(hip,knee,ank,toe,params)
            dest[2]=add(mul(knee,.85),mul(lerp(hip,ank,.5),.15))
            skin(scene,self.parts[i,'leg'],source,[screen(v) for v in dest],[70,70,61,52,42,36,36,48,51],scale)
        def arm(a):
            i=a['side'];sh,el,wr,hand=(a[k] for k in ('shoulder','elbow','wrist','hand'))
            ys=[286,321,395,478,536,590,656,717,770,836,872]
            xs=[377,375,348,311,288,256,222,192,178,167,158]
            if i==1:xs=[1024-x for x in xs]
            source=list(zip(xs,ys))
            # Keep the painted hand itself intact. Rings interpolate through wrist and palm.
            params=[(0,-.16),(0,0),(0,.35),(0,.73),(0,1),(1,.3),(1,.66),(1,1),(2,.44),(2,1),(2,1.3)]
            dest=joint_path(sh,el,wr,hand,params)
            skin(scene,self.parts[i,'arm'],source,[screen(v) for v in dest],[68,69,60,55,53,50,48,39,48,42,38],scale)
        arm(p['arms'][0])
        if shot!=3:arm(p['arms'][1])
        torso=self.parts['torso']
        if shot==4:
            if face_override is not None:
                from expression_rig import deform
                torso=deform(torso,*face_override)
            else:torso=facial(torso,t)
        # Shorten the free skirt fabric while sitting; shoulder/hip remain intact.
        if p['seat']>0:
            topcrop=torso.crop((0,0,1024,810));bottom=torso.crop((0,810,1024,1067))
            tmp=Image.new('RGBa',torso.size);tmp.paste(topcrop,(0,0));tmp.paste(bottom.resize((1024,round(257*(1-.46*p['seat']))),Image.Resampling.BICUBIC),(0,810));torso=tmp
        head=add(root,rot((0,-560),lean))
        draw('torso',(512,810),(512,250),root,head,im=torso)
        if shot==3:arm(p['arms'][1])
        return scene.convert('RGB')

def score(path):
    sr=24000;t=np.arange(sr*DURATION)/sr;x=np.zeros_like(t)
    for j,f in enumerate([220,261.63,329.63,392,293.67,261.63,196,220,261.63,329.63]*2):
        k=round(j*.75*sr);n=min(len(t)-k,round(2*sr))
        if n<1:continue
        u=np.arange(n)/sr;x[k:k+n]+=.09*(1-np.exp(-u/.028))*np.exp(-u/.43)*(np.sin(math.tau*f*u)+.15*np.sin(math.tau*f*2*u))
    x+=.018*np.sin(math.tau*130.813*t)*(.8+.2*np.sin(t*.9))
    x*=np.minimum(1,t/.2)*np.minimum(1,(DURATION-t)/.5)
    with wave.open(str(path),'wb') as f:f.setparams((1,2,sr,0,'NONE','not compressed'));f.writeframes((32767*x.clip(-1,1)).astype('<i2').tobytes())

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);ap.add_argument('--preview',action='store_true');a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    r=Renderer()
    if a.preview:
        ts=[.1,.42,.8,1.3,3.15,3.43,3.78,4.1,6.1,7.25,8.65,9.4,10.2,11.2,12.2,13.45,14.75]
        ims=[]
        for i,t in enumerate(ts):
            im=r.frame(t);im.save(a.out/f'{i:02}.png');ims.append(im.resize((180,320)))
        sheet=Image.new('RGB',(180*6,344*3),'#efe6d9');d=ImageDraw.Draw(sheet)
        for i,(im,t) in enumerate(zip(ims,ts)):
            x=i%6*180;y=i//6*344;sheet.paste(im,(x,y));d.text((x+4,y+320),f'{t:.2f}s',fill='black')
        sheet.save(a.out/'contact.jpg',quality=92);return
    wav=a.out/'score.wav';score(wav);target=a.out/'Hybrid-Watercolor-V10-Articulated-Motion.mp4'
    ff=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(wav),'-c:v','libx264','-crf','18','-preset','fast','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart','-shortest',str(target)],stdin=subprocess.PIPE)
    try:
        for i in range(FPS*DURATION):
            ff.stdin.write(r.frame((i+.5)/FPS).tobytes())
            if i%60==0:print(f'{i}/{FPS*DURATION}',flush=True)
        ff.stdin.close()
        if ff.wait():raise RuntimeError('ffmpeg failed')
    except BaseException:ff.kill();ff.wait();raise
    print(target,flush=True)
if __name__=='__main__':main()
