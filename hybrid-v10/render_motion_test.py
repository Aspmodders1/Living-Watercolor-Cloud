#!/usr/bin/env python3
"""Hybrid V10 proof of concept: original painted RGBA art, non-rigid texture
animation and separate background/camera layers. No API or GPU during render.
Motion test only: not a replacement for V9 talking/walking/hug rigs."""
import argparse, json, math, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT=Path(__file__).resolve().parent
FPS=30
DURATION=10
W,H=720,1280
CHAR_WORLD_SCALE=.64
BASE_X=360-496*CHAR_WORLD_SCALE
BASE_Y=1116-1525*CHAR_WORLD_SCALE

def load_asset(name):
    path=ROOT/'assets'/f'{name}.png'
    if not path.exists():path=path.with_suffix('.webp')
    return Image.open(path)

def ease(x):
    x=max(0,min(1,x));return x*x*(3-2*x)
def smooth(lo,hi,x):return ease((x-lo)/(hi-lo))
def gauss(x,y,cx,cy,rx,ry):return math.exp(-.5*((x-cx)/rx)**2-.5*((y-cy)/ry)**2)
def pulse(t,c,r):
    u=abs(t-c)/r
    return .5+.5*math.cos(math.pi*u) if u<1 else 0.
def blink(t,side):
    # Rapid close then reopen with small natural left/right timing difference.
    return max(pulse(t,c+(0.009 if side else 0),.135) for c in (1.7,4.55,7.78,9.52))
def expression(t):
    # Unhurried smile resolves during the final shot.
    return .3+.7*ease((t-5.8)/2.0)-.45*ease((t-8.7)/1.1)
def face_map(x,y,t):
    dx=0.;dy=0.;ex=expression(t)
    # The original eye pixels are compressed toward their eyelid line; adjacent
    # skin smoothly fills the former aperture. No replacement vector eyeballs.
    for i,(cx,cy) in enumerate(((477.,138.),(533.,128.))):
        b=blink(t,i)
        w=1-smooth(14.,23.,abs(x-cx))
        d=y-(cy+1.1);rad=18.;half=9.0
        if abs(d)<rad and w>0 and b>0:
            s=1-.965*b;bound=half*s;a=abs(d)
            if a<=bound:old=a/max(s,.035)
            else:old=half+(a-bound)*(rad-half)/max(1e-6,rad-bound)
            dy+=(math.copysign(old,d)-d)*w
        # Subtle eyebrow microexpression, separate from eye closure.
        dy+=1.25*ex*gauss(x,y,cx,cy-18,16,7)
    # Smile corners and cheek rise use small, localized texture deformation.
    for cx,cy in ((490.,186.),(538.,179.)):
        dy+=2.2*ex*gauss(x,y,cx,cy,7.5,8.5)
    dx+=.6*math.sin(t*1.3)*gauss(x,y,509,180,18,15)
    return x+dx,y+dy
FACE=(419,87,576,211)
def mesh_image(im,xs,ys,fn):
    coords={(x,y):fn(x,y) for x in xs for y in ys}
    m=[]
    for l,r in zip(xs,xs[1:]):
        for top,bottom in zip(ys,ys[1:]):
            m.append(((l,top,r,bottom),(*coords[l,top],*coords[l,bottom],*coords[r,bottom],*coords[r,top])))
    return im.transform(im.size,Image.Transform.MESH,m,resample=Image.Resampling.BICUBIC)
def facial_layer(im,t):
    l,top,r,bottom=FACE;face=im.crop(FACE);w,h=face.size
    xs=sorted(set([0,w,*range(0,w,3)]));ys=sorted(set([0,h,*range(0,h,2)]))
    def fn(x,y):
        a,b=face_map(x+l,y+top,t)
        # displacement fades at cropped patch edge; no visible seam.
        f=min(smooth(0,10,x),smooth(0,10,w-x),smooth(0,9,y),smooth(0,9,h-y))
        return x+(a-x-l)*f,y+(b-y-top)*f
    q=mesh_image(face,xs,ys,fn)
    out=im.copy();out.paste(q,(l,top));return out
def body_map(x,y,t):
    # Foot anchors are invariant; the motion is an inverse deforming mesh.
    foot=1-smooth(1390,1480,y)
    torso=gauss(x,y,505,605,245,470)
    sway=8.0*math.sin(t*1.25+.12)+1.5*math.sin(t*.45)
    br=math.sin(t*math.tau*.46)
    dx=(sway*foot*max(.3,torso)) + (x-505)*.011*br*gauss(x,y,505,390,190,210)
    dy=2.4*br*gauss(x,y,505,410,250,265)
    # Independent arm swings, small enough to preserve natural elbow proportions.
    for side,cx,amp in ((-1,300,19.5),(1,695,16.0)):
        f=gauss(x,y,cx,693,61,206)*smooth(405,690,y)*(1-smooth(900,978,y))
        dx+=side*amp*math.sin(t*1.8+side*.85)*f
        dy+=8.0*math.sin(t*1.8+side*.9)*f
    # Head tilt with a soft blend through the neck and shoulders.
    theta=math.radians(3.3)*math.sin(t*1.15-.5)
    f=1-smooth(220,340,y)
    vx=x-505;vy=y-248
    dx+=(vx*(math.cos(theta)-1)-vy*math.sin(theta))*f
    dy+=(vx*math.sin(theta)+vy*(math.cos(theta)-1))*f
    # Independent braid tip and drape movement (keeps garment texture intact).
    dx+=5.6*math.sin(t*2.3-y*.016)*gauss(x,y,445,458,37,89)
    dx+=4.7*math.sin(t*1.72+y*.012)*gauss(x,y,574,1230,165,210)*foot
    return x-dx,y-dy
def make_rig(asset,t):
    face=facial_layer(asset,t)
    x0=180;x1=820;y0=0;y1=1536
    src=face.crop((x0,y0,x1,y1));w,h=src.size
    xs=sorted(set([0,w,*range(0,w,20)]));ys=sorted(set([0,h,*range(0,h,21)]))
    def fn(x,y):
        a,b=body_map(x+x0,y,t);return a-x0,b
    out=mesh_image(src,xs,ys,fn)
    return out,x0
def camera(t):
    # Three deliberate coverage shots: full, medium, close.
    if t<3.4:
        u=ease(t/3.4);return 1.00+.07*u,360-7*u,640-13*u,'wide'
    if t<6.7:
        u=ease((t-3.4)/3.3);return 1.48+.10*u,360+8*u,465-21*u,'medium'
    u=ease((t-6.7)/3.3);return 3.02+.12*u,360-7*u,310-7*u,'close'
def rect_for(zoom,cx,cy):
    cw,ch=W/zoom,H/zoom
    l=max(0,min(W-cw,cx-cw/2));t=max(0,min(H-ch,cy-ch/2))
    return l,t,l+cw,t+ch
def cover(im):
    # World background plate; high-resolution source preserved at crop time.
    w,h=im.size;ratio=W/H
    if w/h>ratio:
        nw=h*ratio;return im.crop((round((w-nw)/2),0,round((w+nw)/2),h))
    nh=w/ratio;return im.crop((0,round((h-nh)/2),w,round((h+nh)/2)))
def paint_frame(asset,bg,t):
    z,cx,cy,shot=camera(t);l,top,r,bottom=rect_for(z,cx,cy)
    # Background and character both follow camera, with restrained background
    # parallax offset on the medium/close shots.
    bw,bh=bg.size
    pp=0.0 if shot=='wide' else 7*math.sin(t*.32)
    lbg=max(0,min(W-(r-l),l+pp));rbg=lbg+(r-l)
    scene=bg.transform((W,H),Image.Transform.EXTENT,(lbg*bw/W,top*bh/H,rbg*bw/W,bottom*bh/H),resample=Image.Resampling.BICUBIC).convert('RGBA')
    # Ground shadow follows the body's feet but not its upper-body sway.
    shadow=Image.new('RGBA',(W,H));d=ImageDraw.Draw(shadow)
    sx=(385-l)*z;sy=(1114-top)*z
    d.ellipse((sx-86*z,sy-14*z,sx+98*z,sy+13*z),fill=(59,37,24,94))
    shadow=shadow.filter(ImageFilter.GaussianBlur(11*z));scene.alpha_composite(shadow)
    art,x0=make_rig(asset,t)
    scale=CHAR_WORLD_SCALE*z;aw=round(art.width*scale);ah=round(art.height*scale)
    # Premultiplied alpha resizing avoids dark translucent fringes.
    art=art.convert('RGBa').resize((aw,ah),Image.Resampling.BICUBIC).convert('RGBA')
    px=round((BASE_X+x0*CHAR_WORLD_SCALE-l)*z);py=round((BASE_Y-top)*z)
    scene.alpha_composite(art,(px,py))
    # Ambient floating sunlit particles, independently animated; no loud overlays.
    atmosphere=Image.new('RGBA',(W,H));d=ImageDraw.Draw(atmosphere)
    for i in range(18):
        xx=(i*91.3+124+17*t+8*math.sin(t*.7+i))%W
        yy=(i*157.1+85-10*t+12*math.sin(t*.55+i))%H
        rr=.7+(i%4)*.26
        alpha=round(15+28*(.5+.5*math.sin(t*1.3+i)))
        d.ellipse((xx-rr,yy-rr,xx+rr,yy+rr),fill=(255,226,162,alpha))
    scene.alpha_composite(atmosphere)
    return scene.convert('RGB')
def write_score(path):
    sr=24000;n=sr*DURATION;t=np.arange(n,dtype=np.float64)/sr
    x=np.zeros(n);notes=[220,261.626,329.628,392,329.628,293.665,261.626,196]
    for j,f in enumerate(notes+notes[:5]):
        st=.12+j*.75
        idx=int(st*sr);count=min(n-idx,int(sr*2.2))
        if count<=0:continue
        u=np.arange(count)/sr;env=(1-np.exp(-u/.02))*np.exp(-u/.48)
        x[idx:idx+count]+=.037*env*(np.sin(math.tau*f*u)+.17*np.sin(math.tau*f*2*u))
    for i,f in enumerate((130.813,164.814,196.0)):
        x+=.012*np.sin(math.tau*f*t+i)*(.5+.5*np.sin(t*.73+i)**2)
    taper=np.minimum(1,t/.2)*np.minimum(1,(DURATION-t)/.4);x*=taper*3.16
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(sr);f.writeframes((x.clip(-1,1)*32767).astype('<i2').tobytes())
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--preview',action='store_true');a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    asset=load_asset('character').convert('RGBA');bg=cover(load_asset('courtyard').convert('RGB'))
    assert asset.size==(1024,1536)
    preview_times=(0.65,1.7,3.75,4.55,6.9,7.78,8.95,9.52)
    if a.preview:
        for j,t in enumerate(preview_times):paint_frame(asset,bg,t).save(a.out/f'frame-{j:02}.png')
        return
    audio=a.out/'score.wav';write_score(audio)
    target=a.out/'Hybrid-Watercolor-V10-Motion-Test.mp4'
    ff=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(audio),'-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart','-shortest',str(target)],stdin=subprocess.PIPE)
    try:
        for i in range(FPS*DURATION):
            t=(i+.5)/FPS
            im=paint_frame(asset,bg,t);ff.stdin.write(im.tobytes())
            if i%60==0:print(f'Frame {i}/{FPS*DURATION}',flush=True)
        ff.stdin.close()
        if ff.wait():raise RuntimeError('encoding failed')
    except BaseException:
        ff.kill();ff.wait();raise
    info={'duration_seconds':DURATION,'fps':FPS,'resolution':[W,H],'frames':FPS*DURATION,'style':'original image-generated watercolor art, layered deterministic texture deformation','motion':['independent eyelid compression','eyebrow and smile deformation','head tilt','torso breath and lean','separate arm sway','braid and drape sway','background/foreground parallax','sunlit particles'],'camera':['wide','medium','close'],'limitations':['not full articulated body IK','no speech or lip-sync in this visual test','one approved character art asset; new poses need additional assets']}
    (a.out/'rig-QA.json').write_text(json.dumps(info,indent=2))
    print('Rendered',target,flush=True)
if __name__=='__main__':main()
