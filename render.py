#!/usr/bin/env python3
"""Original watercolor motion renderer, CPU-only, deterministic."""
import argparse, json, math, os, random, shutil, subprocess, tempfile, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT=Path(__file__).resolve().parent
W,H=720,1280
INK=(59,49,47)
def clamp(x,a=0,b=1): return max(a,min(b,x))
def smooth(x): x=clamp(x); return x*x*(3-2*x)
def mix(a,b,t): return tuple(int(x+(y-x)*t) for x,y in zip(a,b))
def curve(points,closed=False,res=8):
    p=list(points)
    if closed: p=[p[-1]]+p+[p[0],p[1]]
    else:p=[p[0]]+p+[p[-1]]
    out=[]
    for i in range(1,len(p)-2):
        a,b,c,d=p[i-1:i+3]
        for j in range(res):
            t=j/res; t2=t*t; t3=t2*t
            out.append(tuple(.5*((2*b[k])+(-a[k]+c[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*t2+(-a[k]+3*b[k]-3*c[k]+d[k])*t3) for k in (0,1)))
    out.append(points[0] if closed else points[-1])
    return out

class Brush:
    def __init__(self,im,seed=0,transform=None):
        self.im=im; self.d=ImageDraw.Draw(im,'RGBA');self.r=random.Random(seed)
        self.s=im.width/W; self.transform=transform or (lambda p:p)
    def pts(self,p):return [(int(self.transform(q)[0]*self.s),int(self.transform(q)[1]*self.s)) for q in p]
    def stroke(self,p,col=INK,width=2,alpha=220,rough=True,closed=False):
        p=curve(p,closed)
        self.d.line(self.pts(p),fill=(*col,int(alpha)),width=max(1,round(width*self.s)),joint='curve')
        if rough:
            for _ in range(2):
                q=[(x+self.r.uniform(-1.5,1.5),y+self.r.uniform(-1.5,1.5)) for x,y in p]
                self.d.line(self.pts(q),fill=(*col,int(alpha*.21)),width=max(1,round(width*.72*self.s)))
    def shape(self,p,col,outline=INK,width=2,alpha=255):
        q=curve(p,True);self.d.polygon(self.pts(q),fill=(*col,int(alpha)))
        if outline:self.stroke(p,outline,width,closed=True)
    def oval(self,x,y,rx,ry,col,alpha=255):
        p=[(x+rx*math.cos(i*math.tau/48),y+ry*math.sin(i*math.tau/48)) for i in range(48)]
        self.d.polygon(self.pts(p),fill=(*col,int(alpha)))
    def hatch(self,x,y,n=8,angle=1.1,spread=28,length=28,col=INK):
        for i in range(n):
            xx=x+i*spread/max(n-1,1); yy=y+self.r.uniform(-5,5)
            l=length*self.r.uniform(.65,1.2)
            self.stroke([(xx,yy),(xx+math.cos(angle)*l,yy+math.sin(angle)*l)],col,.9,self.r.randint(30,80),False)

def field_noise(w,h,seed):
    r=np.random.default_rng(seed); z=r.normal(0,1,(h,w)).astype('float32')
    for a,b,amp in [(18,32,2.7),(80,140,1.2),(5,8,2.0)]:
        small=Image.fromarray(np.uint8(np.clip(r.normal(127,42,(b,a)),0,255))).resize((w,h),Image.Resampling.BICUBIC)
        z+=(np.asarray(small,dtype=np.float32)-127)/42*amp
    return z

def background(size,dark,seed):
    im=Image.new('RGB',size,(243,232,211) if not dark else (220,225,224)); b=Brush(im,seed)
    r=random.Random(seed)
    # Layered wet washes: broad transparent pigments, feathered edges.
    wash=Image.new('RGBA',size); wb=Brush(wash,seed)
    sky=(194,158,118) if not dark else (79,109,142)
    for _ in range(43):
        x=r.uniform(-100,820); y=r.uniform(-180,680)
        wb.oval(x,y,r.uniform(90,330),r.uniform(30,160),sky,r.randrange(8,35))
    wash=wash.filter(ImageFilter.GaussianBlur(size[0]*.047))
    im.paste(wash,(0,0),wash)
    b=Brush(im,seed)
    # distant hills, broken edges, negative space
    for i in range(5):
        y=580+i*67; tone=mix((175,183,163),(84,120,115),i/5) if not dark else mix((165,181,191),(61,87,109),i/5)
        p=[(-80,1280),(-80,y)]+[(x,y+35*math.sin(x/155+i*2)+r.uniform(-32,26)) for x in range(0,821,82)]+[(840,1280)]
        b.shape(p,tone,None,alpha=85+i*18)
    # moon/sun with watercolor halo 
    moon=(230,186,105) if not dark else (237,232,206)
    for i in range(8,0,-1):b.oval(538,280,52+i*5,52+i*5,moon,11)
    b.oval(538,280,47,47,moon,170)
    # thin silhouettes of reeds and wildflowers
    for i in range(68):
        x=r.randrange(-30,750); y=r.randrange(840,1310); l=r.randrange(35,160)
        col=(91,105,79) if not dark else (64,87,102)
        bend=r.randint(-32,32)
        b.stroke([(x,y),(x+bend*.3,y-l*.55),(x+bend,y-l)],col,r.uniform(.7,2.3),r.randint(45,145))
        if i%4==0:
            b.oval(x+bend,y-l,3,5,(139,87,72) if not dark else (104,127,151),135)
    # gnarled branches framing from upper left
    tree=(89,83,65) if not dark else (64,77,88)
    b.shape([(-30,0),(42,-15),(31,85),(51,153),(98,205),(176,240),(243,277),(160,250),(76,230),(17,180),(-27,153)],tree,None,alpha=185)
    for p in [[(46,145),(105,123),(171,72),(204,16)],[(87,208),(140,169),(181,149),(231,152)],[(162,242),(213,218),(273,221),(309,255)],[(28,72),(82,54),(121,10)]]:
        b.stroke(p,tree,4.3,155)
        for k in range(7):
            x,y=p[-1]; x+=r.uniform(-40,40); y+=r.uniform(-25,35)
            b.oval(x,y,r.uniform(5,14),r.uniform(3,8),(178,110,99) if not dark else (116,139,155),r.randint(35,100))
    return im

def character(im,t,mood,blink,gesture,seed):
    # Coordinates of original hand-drawn character; stable silhouette plus articulated shifts.
    breath=math.sin(t*math.tau*.43)*3
    tilt=4*math.sin(t*1.2)-mood*7
    def tr(p):
        x,y=p
        # breathing and subtle head tilt, anchor at shoulders
        a=tilt*math.pi/180*max(0,min(1,(790-y)/140))
        x0,y0=x-350,y-720
        return 350+x0*math.cos(a)-y0*math.sin(a),720+x0*math.sin(a)+y0*math.cos(a)+breath
    b=Brush(im,seed, tr)
    hair=mix((57,53,48),(47,55,66),mood)
    skin=mix((228,181,145),(194,170,159),mood)
    shade=mix((171,112,99),(144,118,132),mood)
    coat=mix((163,100,69),(80,105,132),mood)
    teal=mix((71,115,109),(64,83,111),mood)
    # hair and loose tresses, animated independently
    sw=math.sin(t*2.4)*8
    b.shape([(258,635),(228,573),(244,468),(296,407),(369,390),(442,421),(475,484),(472,582),(501+sw,681),(477+sw,744),(404,751),(296,749),(216-sw,713)],hair,INK,3)
    b.shape([(276,552),(247,604),(253-sw,688),(231-sw,759),(277,724),(292,637)],mix(hair,(100,82,67),.15),INK,2)
    b.shape([(445,546),(465,608),(468+sw,675),(498+sw,727),(455,719),(425,640)],hair,INK,2)
    # body, shawl, neck
    b.shape([(298,708),(275,759),(220,780),(173,855),(121,1142),(162,1282),(554,1282),(590,1155),(539,880),(493,790),(413,752),(404,693)],coat,INK,3.4)
    b.shape([(304,707),(313,679),(399,676),(408,740),(391,771),(353,786),(313,763)],skin,INK,2.2)
    b.shape([(250,768),(280,760),(324,806),(359,852),(420,807),(466,771),(497,795),(448,886),(402,921),(337,957),(278,921),(231,865)],teal,INK,2.6)
    b.shape([(242,785),(280,810),(322,866),(354,898),(413,860),(465,798),(446,844),(401,904),(337,937),(285,904),(249,856)],mix(teal,INK,.4),None,alpha=46)
    b.stroke([(261,785),(310,850),(355,879),(409,855),(469,798)],mix(teal,(225,202,157),.6),5,180)
    # translucent pigment pooling along fabric folds
    b.shape([(196,838),(222,906),(205,1092),(162,1248),(144,1170),(171,984)],mix(coat,INK,.42),None,alpha=41)
    b.shape([(498,887),(522,979),(570,1161),(553,1247),(511,1116),(492,1001)],mix(coat,INK,.5),None,alpha=52)
    b.shape([(297,970),(319,955),(310,1127),(287,1242),(280,1166)],(241,197,144),None,alpha=30)
    b.stroke([(204,850),(201,987),(165,1164)],INK,2,140)
    b.stroke([(498,851),(526,967),(531,1189)],INK,2,140)
    b.stroke([(285,935),(273,1081),(253,1230)],mix(coat,INK,.4),3,140)
    b.stroke([(420,939),(441,1064),(476,1223)],mix(coat,INK,.4),2,110)
    for i in range(12):
        x=216+i*26; b.stroke([(x,1171),(x+7,1210),(x+10,1260)],mix(coat,INK,.5),1,72)
    # face with shifting eyes and mouth
    b.shape([(271,493),(293,454),(345,450),(402,460),(444,495),(451,555),(441,615),(412,661),(371,685),(335,682),(300,661),(275,625),(260,570)],skin,INK,2.8)
    b.shape([(263,554),(250,544),(244,556),(251,587),(267,594)],skin,INK,1.7)
    b.shape([(446,554),(460,546),(466,560),(457,588),(442,595)],skin,INK,1.7)
    # soft localized warm and cool skin washes
    b.shape([(274,517),(274,558),(281,608),(303,646),(332,669),(303,650),(277,625),(262,576)],shade,None,alpha=48)
    b.shape([(433,509),(443,553),(435,607),(412,646),(382,674),(413,661),(440,615),(451,555)],shade,None,alpha=36)
    for cx in (291,417):
        for i in range(4):
            b.oval(cx,602,28-i*4,13-i*2,shade,13+i*2)
    b.oval(352,602,9,4,(255,228,181),44)
    # soft watercolor reflected light
    b.oval(318,493,35,18,(255,232,190),32)
    # fringe and textured wisps
    b.shape([(256,529),(245,489),(264,448),(306,426),(354,414),(411,434),(446,461),(458,520),(429,490),(398,467),(373,467),(339,485),(302,500),(281,533)],hair,INK,2.8)
    for p in [[(260,490),(290,455),(331,441)],[(287,495),(335,456),(375,441)],[(350,471),(392,448),(429,468)],[(424,471),(451,497),(456,532)],[(241,583),(239-sw,648),(254-sw,698)],[(470,610),(484+sw,690),(478+sw,716)]]:
        b.stroke(p,(135,113,91),1.5,110)
    # brow, eye aperture and pupil motion. blink in [0,1].
    eye_open=(1-blink)*mix((16,), (10,), mood)[0]+.5
    for cx,sign in [(310,-1),(399,1)]:
        cy=555+1.4*math.sin(t*1.7)
        b.stroke([(cx-21,cy-26+(5*mood if sign<0 else -5*mood)),(cx,cy-32),(cx+22,cy-25+(-5*mood if sign<0 else 5*mood))],INK,2.9)
        top=[(cx-23,cy),(cx-11,cy-eye_open*.83),(cx+3,cy-eye_open),(cx+22,cy+1)]
        bot=[(cx+22,cy+1),(cx+3,cy+eye_open*.63),(cx-12,cy+eye_open*.45),(cx-23,cy)]
        b.shape(top+bot[1:-1],(246,230,210),INK,1.9)
        if eye_open>3:
            px=cx+5*math.sin(t*.6)+4*(1-mood)
            b.oval(px,cy-1,8.5,min(10,eye_open*.8),(57,55,53));b.oval(px-3,cy-4,2.3,2.3,(255,248,218),230)
        b.stroke(top,INK,2.6)
        b.stroke([(cx-16,cy+15),(cx,cy+18),(cx+14,cy+15)],shade,1,90)
    b.stroke([(357,559),(351,579),(347,593),(360,596)],shade,1.7,200)
    # mouth: a smile gently becomes grief, with trembling corners
    mouth=1-mood; q=math.sin(t*19)*mood*1.1
    b.shape([(332,624+6*mood),(347,624+q),(358,626-3*mood),(373,624+6*mood),(359,631+mouth*8),(346,631+mouth*8)],mix(shade,INK,.30),INK,1.1)
    b.stroke([(332,624+6*mood),(348,624+q),(358,626-3*mood),(373,624+6*mood)],INK,1.65,190)
    b.stroke([(343,646),(354,648),(365,645)],shade,1.15,100)
    # falling tear tracks
    if mood>.62:
        drop=smooth((mood-.62)/.38); phase=((t-6)*.45)%1
        y=569+phase*69; x=407+phase*9
        b.stroke([(411,569),(413,598),(416,630)],(124,154,170),2,100*drop)
        b.shape([(x,y-8),(x-4,y),(x,y+6),(x+4,y)],(183,203,207),None,alpha=int(drop*190))
        b.oval(x-1,y-1,1.5,2.4,(252,244,229),int(drop*220))
    b.hatch(276,630,7,1.0,18,18,shade)
    b.hatch(426,615,6,1.1,14,15,shade)
    # raised forearm moves toward floating petal; fingers drawn individually 
    gx=gesture*45; gy=gesture*72
    b.shape([(484,866),(515,839),(524,774-gy*.23),(545-gx*.25,713-gy*.35),(571-gx*.25,729-gy*.35),(578,829),(554,925),(507,960)],coat,INK,2.6)
    handx=550-gx*.25; handy=714-gy*.35
    b.shape([(handx-12,handy+12),(handx-23,handy-9),(handx-40,handy-28),(handx-36,handy-36),(handx-21,handy-20),(handx-23,handy-53),(handx-17,handy-59),(handx-9,handy-34),(handx-6,handy-55),(handx,handy-55),(handx+3,handy-30),(handx+11,handy-43),(handx+16,handy-39),(handx+14,handy-11),(handx+10,handy+12)],skin,INK,2)
    b.stroke([(handx-10,handy-25),(handx-6,handy-13),(handx+5,handy-9)],shade,1.2)
    b.hatch(514,867,5,1.4,20,30,mix(coat,INK,.65))
    # wind-shifted scarf tail
    b.shape([(459,804),(502,806),(557+sw*2,850),(607+sw*3,874),(643+sw*2,857),(628+sw*3,894),(568+sw*2,903),(506,875),(477,847)],teal,INK,1.8)
    b.stroke([(495,828),(555+sw*2,870),(611+sw*3,884)],mix(teal,(217,196,153),.6),2,140)

def blink_at(t):
    return max((max(0,1-abs(t-c)/.105) for c in (2.1,4.65,7.3,10.75)),default=0)

def render_frame(t,bg_a,bg_b,noise,seed,cfg):
    t=t*12/cfg['duration']
    phase=smooth((t-4.1)/2.8)
    # organic watercolor bleed, reaches the entire canvas
    yy=np.linspace(-1,1,bg_a.height)[:,None]
    if phase<=0:im=bg_a.copy()
    elif phase>=1:im=bg_b.copy()
    else:
        edge=phase*2.9-1.45
        a=np.clip((edge-yy+noise*.026)/.32+.5,0,1)
        im=Image.fromarray(np.uint8(np.asarray(bg_a)*(1-a[:,:,None])+np.asarray(bg_b)*a[:,:,None]))
    mood=smooth((t-4.4)/2.5)*(.9-.30*smooth((t-10)/2))
    gesture=smooth((t-.6)/2)*(1-smooth((t-5)/3))
    character(im,t,mood,blink_at(t),gesture,seed)
    b=Brush(im,seed)
    # drifting petals and main story petal; no repeated stills.
    for i in range(13):
        r=random.Random(seed+i*991)
        x=(r.uniform(-170,710)+t*r.uniform(10,30)+35*math.sin(t*.9+i))%850-65
        y=(r.uniform(100,1200)+t*r.uniform(18,45))%1390-55
        a=t*1.8+i
        col=mix((177,112,99),(130,156,174),phase)
        b.shape([(x-5*math.cos(a),y-7),(x+7,y-4),(x+5*math.sin(a),y+8),(x-6,y+2)],col,None,alpha=100+i*7)
    x=541-27*smooth(t/4)+80*smooth((t-5)/5)
    y=400+245*smooth(t/4)-100*smooth((t-5)/4)
    b.shape([(x,y-12),(x+15,y-3),(x+9,y+9),(x-5,y+16),(x-9,y+4)],mix((203,112,92),(149,170,185),phase),INK,1.1,210)
    b.stroke([(x-3,y+10),(x+3,y)],(239,211,184),1,160)
    # organic grain, pigment granulation shared across frames to avoid flicker.
    arr=np.asarray(im,dtype=np.float32); luminance=arr.mean(axis=2)
    arr+=noise[:,:,None]*(.85+((255-luminance)/100))[:,:,None]
    im=Image.fromarray(np.uint8(np.clip(arr,0,255)))
    # slow optical dolly with held final beat.
    z=1+.055*smooth(t/10); w,h=im.size; cw,ch=int(w/z),int(h/z)
    left=(w-cw)//2; top=int((h-ch)*.42)
    return im.crop((left,top,left+cw,top+ch)).resize((w,h),Image.Resampling.BICUBIC)

def run(cmd):subprocess.run([str(x) for x in cmd],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
def wav_read(path,sr):
    with wave.open(str(path),'rb') as f:
        assert f.getframerate()==sr and f.getnchannels()==1 and f.getsampwidth()==2
        return np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768
def make_audio(cfg,out,work):
    sr=48000;n=round(cfg['duration']*sr); tt=np.arange(n)/sr
    rng=np.random.default_rng(cfg['seed']); white=rng.normal(0,1,n)
    # Wind and original quiet pentatonic score (no borrowed music).
    env=np.interp(tt,np.linspace(0,cfg['duration'],70),rng.uniform(.1,.8,70))
    wind=np.convolve(white,np.ones(25)/25,mode='same')*env*.038
    amb=wind
    for start,f in [(0.3,392),(1.7,523.25),(3.1,659.25),(5.7,349.23),(7.2,293.66),(9.6,392),(10.7,523.25)]:
        u=tt-start; e=np.where(u>=0,np.exp(-np.maximum(u,0)*1.85)*(1-np.exp(-np.maximum(u,0)*20)),0)
        amb+=.021*e*(np.sin(2*np.pi*f*u)+.22*np.sin(4*np.pi*f*u))
    voice=np.zeros(n,dtype=np.float32)
    for i,cue in enumerate(cfg.get('narration',[])):
        wav=work/f'voice{i}.wav'
        if cue.get('file'):
            source=Path(cue['file']);source=source if source.is_absolute() else ROOT/source
            run(['ffmpeg','-y','-loglevel','error','-i',source,'-ar',sr,'-ac',1,'-c:a','pcm_s16le',wav])
        else:
            txt=work/f'line{i}.txt';txt.write_text(cue['text'],encoding='utf8')
            run(['ffmpeg','-y','-loglevel','error','-f','lavfi','-i',f"flite=textfile={txt}:voice={cue.get('voice','slt')}",'-ar',sr,'-ac',1,wav])
        v=wav_read(wav,sr); start=round(cue['at']*sr); end=min(n,start+len(v))
        if start<0 or start>=n or end-start<len(v)-sr*.075:raise ValueError(f'Narration cue {i} exceeds timeline')
        # voice peak with 10ms crossfades
        v=v[:end-start]; peak=max(.0001,float(np.max(np.abs(v))));v=v*.55/peak
        fade=min(480,len(v)//2);v[:fade]*=np.linspace(0,1,fade);v[-fade:]*=np.linspace(1,0,fade)
        voice[start:end]+=v
    active=np.abs(voice)>.012
    # spread activity backwards/forwards, low-pass smoother to remove pumping
    indices=np.flatnonzero(active); duck=np.ones(n,dtype=np.float32)
    if len(indices):
        for start,end in zip(np.r_[indices[0],indices[1:][np.diff(indices)>sr*.11]],np.r_[indices[:-1][np.diff(indices)>sr*.11],indices[-1]]):
            duck[max(0,start-2400):min(n,end+6500)]=.38
    mono=np.clip(voice+amb*duck,-.96,.96)
    with wave.open(str(out),'wb') as wf:
        wf.setnchannels(1);wf.setsampwidth(2);wf.setframerate(sr);wf.writeframes(np.int16(mono*32767).tobytes())

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--config',default=str(ROOT/'demo.json'));ap.add_argument('--output',default='demo.mp4');ap.add_argument('--size',type=int,default=540,help='width (multiple of 18 preferred)');ap.add_argument('--samples',type=int,default=1,choices=[1,2,3,4],help='temporal subframe samples; 1 disables motion blur');ap.add_argument('--frame',type=float,help='save one PNG instead');args=ap.parse_args()
    cfg=json.loads(Path(args.config).read_text());width=args.size;height=round(width*16/9/2)*2
    if width%2 or width<180:raise ValueError('width must be even and ≥180')
    if not 4 <= cfg['duration'] <= 60:raise ValueError('duration must be 4 to 60 seconds; adjust narration cues accordingly')
    fps=int(cfg['fps']);seed=int(cfg['seed']);size=(width,height)
    a,b=background(size,False,seed),background(size,True,seed)
    noise=field_noise(width,height,seed)
    if args.frame is not None:
        render_frame(args.frame,a,b,noise,seed,cfg).save(args.output);return
    out=Path(args.output).resolve();out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='lwc-') as d:
        work=Path(d); vid=work/'silent.mp4'; snd=work/'mix.wav'
        make_audio(cfg,snd,work)
        ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{width}x{height}','-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p',str(vid)],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            for j in range(round(cfg['duration']*fps)):
                t=j/fps
                # Continuous procedural pose functions support arbitrary subframe sampling.
                if args.samples==1:
                    frame=render_frame(t,a,b,noise,seed,cfg)
                else:
                    # shutter sampling: lightweight temporal integration (not 909-fps output).
                    frames=[np.asarray(render_frame(max(0,t+(k/(args.samples-1)-.5)*.5/fps),a,b,noise,seed,cfg),dtype=np.float32) for k in range(args.samples)]
                    frame=Image.fromarray(np.uint8(np.mean(frames,axis=0)))
                ff.stdin.write(frame.tobytes())
                if j%(fps*2)==0:print(f'Rendered {j}/{round(cfg["duration"]*fps)} frames',flush=True)
            ff.stdin.close(); err=ff.stderr.read(); code=ff.wait()
            if code:raise RuntimeError(err.decode())
        except BaseException:
            ff.kill();ff.wait();raise
        run(['ffmpeg','-y','-loglevel','error','-i',vid,'-i',snd,'-map','0:v','-map','1:a','-c:v','copy','-af','loudnorm=I=-16:TP=-1.5:LRA=7','-ar','48000','-c:a','aac','-b:a','160k','-movflags','+faststart','-t',str(cfg['duration']),out])
    print(f'Finished: {out}',flush=True)

if __name__=='__main__':main()
