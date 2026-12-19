#!/usr/bin/env python3
"""Original layered watercolor story renderer. CPU only, structured scene input."""
import argparse, math, random, json, subprocess, sys, tempfile, wave, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from render import Brush, field_noise, clamp, smooth, mix, W, H, INK
from compile_story import compile_story
ROOT=Path(__file__).resolve().parent
SR=24000
def color(s): return tuple(int(s[i:i+2],16) for i in (1,3,5))
def lerp(a,b,t):return a+(b-a)*t
def pt(a,b,t):return tuple(lerp(x,y,t) for x,y in zip(a,b))
def shade(c,q=.3):return mix(c,INK,q)
def line(b,p,c=INK,w=1.5,a=180):b.stroke(p,c,w,a)
PALETTES={
'dusk':((241,224,200),(195,142,119),(109,119,113),(93,119,104),(111,95,74)),
'storm':((184,201,207),(101,133,156),(78,105,125),(69,104,103),(88,106,111)),
'night':((184,197,203),(83,111,143),(69,94,120),(64,102,98),(70,86,100)),
'warm':((246,226,188),(222,162,100),(135,155,128),(104,132,96),(155,111,79))}
def tree(b,x,base,h,r,night=False):
    c=(67,81,79) if night else (99,88,73);w=h*.075
    b.shape([(x-w,base),(x-w*.6,base-h*.54),(x-8,base-h),(x+w*.7,base-h*.66),(x+w,base)],c,None,alpha=140)
    for k in range(4):
        xx=x+(-1 if k%2 else 1)*h*(.16+k*.035);yy=base-h*(.83-k*.12)
        line(b,[(x,base-h*(.5-k*.045)),(lerp(x,xx,.55),yy+20),(xx,yy)],c,2.8,155)
        for j in range(6):
            b.oval(xx+r.uniform(-48,48),yy+r.uniform(-23,24),r.uniform(16,58),r.uniform(12,35), (68,108,101) if night else (108,144,103),r.randint(22,78))
    line(b,[(x-4,base-50),(x+2,base-h*.4),(x-2,base-h*.65)],(178,150,123),1.6,95)

def paint_background(size,scene,seed):
    mood=scene['mood'];loc=scene['location'];night=mood in ('storm','night');sky,cloud,hills,ground,dirt=PALETTES[mood]
    im=Image.new('RGB',size,sky);r=random.Random(seed);b=Brush(im,seed)
    # Wet washes painted in bands; stable grain later.
    wash=Image.new('RGBA',size);wb=Brush(wash,seed)
    for k in range(35):
        wb.oval(r.uniform(-100,820),r.uniform(-80,700),r.uniform(80,260),r.uniform(35,150),cloud,r.randint(9,34))
    wash=wash.filter(ImageFilter.GaussianBlur(size[0]*.055));im.paste(wash,(0,0),wash);b=Brush(im,seed)
    # distant mist, mountains and sun/moon
    for layer in range(5):
        y=510+layer*67
        pts=[(-100,1280),(-100,y)]+[(x,y+65*math.sin(x/185+layer*1.5)+r.uniform(-34,34)) for x in range(0,821,82)]+[(820,1280)]
        b.shape(pts,mix(sky,hills,.36+.12*layer),None,alpha=170)
    celestial=(245,217,158) if not night else (228,222,183)
    if mood!='storm':
        for k in range(7,0,-1):b.oval(525,256,37+k*7,37+k*7,celestial,10)
        b.oval(525,256,41,41,celestial,185)
    b.shape([(-100,920),(45,810),(205,860),(335,817),(505,870),(810,785),(810,1280),(-100,1280)],ground,None)
    if loc=='bridge':
        water=mix((92,145,151),sky,.25)
        b.shape([(-100,875),(150,835),(345,855),(580,850),(820,813),(820,1280),(-100,1280)],water,None)
        for k in range(37):
            x=r.uniform(-70,760);y=r.uniform(885,1280)
            line(b,[(x,y),(x+r.uniform(12,100),y+r.uniform(-4,4))],sky,1.2,r.randint(30,90))
        # curved bridge deck and rail architecture
        b.shape([(-50,1010),(140,955),(360,930),(570,953),(770,1010),(770,1100),(570,1050),(360,1024),(140,1055),(-50,1100)],dirt,INK,2.5)
        for x in range(-20,790,48):
            y=930+((x-360)/420)**2*80
            line(b,[(x,y+16),(x+4,y+83)],shade(dirt,.5),2.5,190)
        for x in range(-20,790,95):
            y=930+((x-360)/420)**2*80
            line(b,[(x,y-90),(x,y+28)],shade(dirt,.6),7,220)
        line(b,[(-60,940),(150,868),(360,840),(570,870),(780,940)],shade(dirt,.42),8,230)
    else:
        # winding ochre footpath, watercolor edge
        b.shape([(-90,1280),(70,1165),(220,1080),(300,1005),(343,900),(365,820),(405,818),(398,932),(465,1030),(603,1152),(820,1280)],dirt,None,alpha=213)
        b.shape([(-80,1280),(75,1190),(225,1100),(316,1025),(350,920),(360,833),(372,830),(362,937),(339,1030),(250,1120),(150,1250)],mix(dirt,sky,.35),None,alpha=78)
    # specific setting details
    if loc in {'grove','path'}:
        for i in range(9 if loc=='grove' else 5):
            x=r.uniform(-40,760); base=r.uniform(820,940); h=r.uniform(170,430)
            tree(b,x,base,h,r,night)
        tree(b,16,1110,660,r,night);tree(b,710,1055,540,r,night)
    elif loc=='village':
        # three small original village houses, one warm-lit doorway
        for x,y,w,h in [(85,850,150,130),(340,810,210,175),(555,865,145,125)]:
            b.shape([(x-w/2,y),(x-w/2,y-h),(x+w/2,y-h),(x+w/2,y)],(179,147,111),shade(dirt,.4),2)
            b.shape([(x-w*.65,y-h+9),(x,y-h-85),(x+w*.65,y-h+9)],(145,91,69),INK,2.5)
            b.shape([(x-20,y),(x-20,y-72),(x+20,y-72),(x+20,y)],(238,192,101),shade(dirt,.4),1.6)
            b.shape([(x-w*.36,y-h+24),(x-w*.13,y-h+24),(x-w*.13,y-h+57),(x-w*.36,y-h+57)],(251,218,139),INK,1.6)
            for k in range(6):line(b,[(x-w*.5+k*w/6,y-h+4),(x-w*.5+k*w/6,y-10)],(136,112,89),.8,50)
    # Brush texture and grass foreground
    for i in range(85):
        x=r.uniform(-40,760);y=r.uniform(820,1300)
        if loc=='bridge' and 875<y<1110:continue
        if loc!='bridge' and abs(x-360)<70+(y-850)*.44:continue
        length=r.uniform(10,64);bend=r.uniform(-16,16)
        line(b,[(x,y),(x+bend*.4,y-length*.6),(x+bend,y-length)],shade(ground,.3),r.uniform(.8,2),r.randint(60,128))
        if i%8==0:b.oval(x+bend,y-length,3,5,(200,153,104),140)
    return im

def pose(actor,local,dur):
    arrive=actor.get('arrive',1)*dur
    v=clamp(local/max(.01,arrive));p=pt(actor['from'],actor['to'],smooth(v))
    dist=math.hypot(actor['to'][0]-actor['from'][0],actor['to'][1]-actor['from'][1])
    moving=actor['motion']!='idle' and v<1 and dist>1
    amplitude=(12 if actor['motion']=='run' else 7) if moving else 0
    freq=2.8 if actor['motion']=='run' else 1.65
    swing=math.sin(local*math.tau*freq)
    bob=(4+amplitude*.28)*abs(swing) if moving else math.sin(local*2.7)*1.1
    return p,moving,amplitude,swing,bob

def paint_actor(im,actor,cfg,local,dur,mouth,seed,holding=False):
    (x,floor,z),moving,amp,swing,bob=pose(actor,local,dur);facing=actor.get('facing',1)
    skin=color(cfg['skin']);hair=color(cfg['hair_color']);coat=color(cfg['coat']);scarf=color(cfg['scarf']);pants=color(cfg['pants'])
    emotion=actor['emotion']
    upset=emotion in {'worried','sad'};happy=emotion in {'happy','kind'};curious=emotion=='curious'
    b0=Brush(im,seed);b0.oval(x,floor+4,46*z,10*z,(52,61,64),55)
    # Body-local joint transforms. The child proportions are original, stable across shots.
    def tr(p):
        px,py=p
        lean=(6 if actor['motion']=='run' and moving else 0)*(1-py/360)
        return x+facing*(px+lean)*z, floor+(py-360-bob)*z
    b=Brush(im,seed,tr)
    # arms/legs articulated around independent phase
    stride=amp*2.6*swing
    for side in (-1,1):
        hip=(side*19,222);knee=(side*20+side*stride*.47,283-amp*abs(swing)*.3)
        foot=(side*21+side*stride,345-max(0,side*swing)*amp*.8)
        # outline then pigmented fabric and boot
        line(b,[hip,knee,foot],shade(pants,.48),18,255)
        line(b,[hip,knee,foot],pants,14,255)
        line(b,[(hip[0]-3,hip[1]+11),(knee[0]-3,knee[1]),(foot[0]-3,foot[1]-5)],mix(pants,(219,209,178),.3),1.8,145)
        fx,fy=foot;b.shape([(fx-10,fy-7),(fx+8,fy-8),(fx+17,fy+3),(fx+15,fy+8),(fx-12,fy+8)],shade(pants,.5),INK,1.3)
    # back hair and face
    if cfg['hair']=='braid':
        sway=math.sin(local*3.8)*8
        b.shape([(-42,35),(-63,63),(-48,107),(-65+sway,148),(-40+sway,176),(-28,144),(-32,96),(45,76),(42,30)],hair,INK,2)
        for k in range(5):b.oval(-45+sway+k*.6,115+k*8,9,8,mix(hair,(125,105,83),.2),110)
        b.shape([(-48+sway,158),(-32+sway,156),(-34+sway,168),(-46+sway,168)],scarf,INK,1.2)
    # torso cloth and neck
    b.shape([(-25,92),(-24,118),(24,118),(22,93)],skin,INK,1.4)
    b.shape([(-28,111),(-47,135),(-52,177),(-42,234),(-3,243),(41,234),(49,180),(42,135),(25,111)],coat,INK,2.4)
    b.shape([(-42,142),(-49,181),(-39,232),(-18,238),(-29,193),(-28,149)],shade(coat,.4),None,alpha=48)
    b.shape([(21,146),(31,179),(35,227),(19,231),(18,190)],mix(coat,(238,209,169),.4),None,alpha=60)
    for k in (158,185,212):
        b.oval(2,k,2.3,2.3,shade(coat,.5),175)
    line(b,[(-28,225),(-5,232),(27,230)],shade(coat,.45),1.6,145)
    # arms, one prop hand remains fixed while walking
    hand=None
    for side in (-1,1):
        upper=(side*41,140)
        if side==-1 and holding:
            elbow=(side*64,169);wrist=(side*70,137)
        else:
            a=-side*stride*.7;elbow=(side*51+a*.5,184);wrist=(side*47+a,217)
        line(b,[upper,elbow,wrist],shade(coat,.4),18,250);line(b,[upper,elbow,wrist],coat,14,255)
        b.oval(*wrist,7.5,9,skin);line(b,[(wrist[0]-4,wrist[1]+1),(wrist[0]+3,wrist[1]+4)],shade(skin,.35),.85,145)
        if side==-1:hand=tr(wrist)
    sw=math.sin(local*4.2)*7
    b.shape([(-28,113),(20,110),(36,122),(28,137),(-22,137),(-36,128)],scarf,INK,1.7)
    b.shape([(18,129),(28,125),(47+sw,153),(64+sw,162),(57+sw,184),(35,171),(21,145)],scarf,INK,1.5)
    line(b,[(30,137),(43+sw,159),(57+sw,168)],mix(scarf,(233,205,156),.55),1.4,175)
    # skull, ears and loose organic watercolor shading
    b.shape([(-48,39),(-41,16),(-18,4),(17,3),(42,16),(49,42),(46,69),(33,89),(1,102),(-29,92),(-44,70)],skin,INK,2.1)
    for cx in (-45,45):
        b.oval(cx,56,7,9,skin);line(b,[(cx-2,53),(cx+1,58)],shade(skin,.42),.8)
    b.shape([(-45,43),(-43,69),(-28,90),(0,97),(-21,86),(-33,64)],shade(skin,.4),None,alpha=42)
    for cx in (-25,25):b.oval(cx,72,11,5,(183,105,91),45)
    if cfg['hair']=='short':
        b.shape([(-50,39),(-51,16),(-38,-1),(-17,-9),(13,-10),(42,4),(53,27),(47,41),(29,23),(17,35),(3,23),(-17,37),(-31,27),(-45,48)],hair,INK,2)
        line(b,[(-35,11),(-20,4),(4,1)],(140,120,96),1.5,110)
    else:
        b.shape([(-49,45),(-50,15),(-34,-4),(3,-13),(34,-2),(49,19),(48,40),(25,24),(10,19),(-9,28),(-30,39),(-42,48)],hair,INK,2)
        line(b,[(-31,12),(-10,1),(13,-3),(35,9)],(141,117,91),1.4,120)
    blink=max(0,1-min(abs((local+seed*.13)%3.6-1.8),.10)/.10)
    eyeh=(4.8+1.8*curious-1.4*upset)*(1-blink)+.3
    for cx in (-18,18):
        by=47+(-2 if upset and cx<0 else 1 if upset else -1)
        line(b,[(cx-9,by),(cx,by-3),(cx+9,by)],INK,1.3,225)
        b.shape([(cx-9,55),(cx,55-eyeh),(cx+9,55),(cx,55+eyeh*.65)],(246,231,208),INK,1.1)
        if eyeh>1.5:b.oval(cx+2,55,2.8,min(3,eyeh*.8),INK);b.oval(cx+1,54,1.0,1.0,(252,248,229))
    line(b,[(1,57),(-2,66),(3,67)],shade(skin,.38),.9,170)
    if mouth>.12:
        m=clamp(mouth);b.shape([(-7-m*3,79),(0,77-m*2),(7+m*3,79),(0,81+m*6)],(99,54,52),INK,1)
        if m>.55:b.oval(0,79,3.6,1.0,(239,216,196),180)
    else:
        by=79+3*upset-2*happy
        line(b,[(-8,by),(0,79+4*happy-3*upset),(8,by)],(109,62,58),1.45,220)
    return hand,z

def lantern(im,hand,z,glow,t,seed):
    if hand is None:return
    x,y=hand;b=Brush(im,seed)
    glow=clamp(glow+.03*math.sin(t*17)) if glow>.01 else 0
    y+=16*z
    if glow:
        for k in range(7,0,-1):b.oval(x,y+24*z,(18+k*7)*z,(22+k*7)*z,(244,186,95),int(glow*9))
    line(b,[(x-12*z,y+5*z),(x-10*z,y-11*z),(x+10*z,y-11*z),(x+12*z,y+5*z)],(75,67,56),1.8*z,225)
    b.shape([(x-16*z,y+1*z),(x+16*z,y+1*z),(x+20*z,y+49*z),(x-20*z,y+49*z)],mix((94,99,95),(251,204,107),glow),INK,1.5*z)
    b.shape([(x-20*z,y+1*z),(x,y-6*z),(x+20*z,y+1*z),(x+16*z,y+9*z),(x-16*z,y+9*z)],(76,67,55),INK,1.2*z)
    b.shape([(x-19*z,y+43*z),(x+19*z,y+43*z),(x+23*z,y+50*z),(x-23*z,y+50*z)],(76,67,55),INK,1.2*z)
    line(b,[(x-11*z,y+9*z),(x-14*z,y+43*z)],(73,65,54),2*z,210)
    line(b,[(x+11*z,y+9*z),(x+14*z,y+43*z)],(73,65,54),2*z,210)
    if glow:b.shape([(x,y+14*z),(x+5*z,y+27*z),(x,y+35*z),(x-5*z,y+29*z)],(255,235,157),None,alpha=220)
def particles(im,scene,t,seed):
    b=Brush(im,seed);r=random.Random(seed+90)
    if scene['weather']=='rain':
        for i in range(68):
            x=(r.uniform(0,800)-t*135)%800-40;y=(r.uniform(0,1350)+t*370)%1350-35
            length=r.uniform(12,35);line(b,[(x,y),(x-8,y+length)],(210,224,225),.9,r.randint(40,120))
    elif scene['weather']=='fireflies':
        for i in range(33):
            X=r.uniform(-40,740);Y=r.uniform(330,1040)
            x=(X+t*18+19*math.sin(t*1.5+i))%760-20;y=Y+20*math.sin(t*.9+i)
            glow=.5+.5*math.sin(t*3+i)
            b.oval(x,y,14,14,(240,209,120),int(glow*15));b.oval(x,y,2.4+glow,2.4+glow,(255,231,145),int(85+glow*155))
    elif scene['weather']=='breeze':
        for i in range(16):
            x=(r.uniform(0,800)+t*27)%800-40;y=r.uniform(210,1050)+20*math.sin(t+i)
            b.shape([(x-4,y-5),(x+7,y),(x,y+6)],(182,120,96),None,alpha=100)

def draw_frame(scene,cfg,local,background,grain,voices,seed):
    im=background.copy();dur=scene['duration'];absolute=scene['start']+local
    # rear-to-front painter's order keeps character identity and overlap stable.
    for j,a in enumerate(sorted(scene['cast'],key=lambda r:pose(r,local,dur)[0][1])):
        is_holder=scene.get('prop',{}).get('owner')==a['character']
        speech=voices.get(a['character'])
        mouth=float(speech[min(len(speech)-1,int(absolute*100))]) if speech is not None else 0
        hand,z=paint_actor(im,a,cfg['characters'][a['character']],local,dur,mouth,seed+int.from_bytes(a['character'].encode()[:2],'little'),is_holder)
        if is_holder:lantern(im,hand,z,lerp(*scene['prop']['glow'],smooth(local/dur)),absolute,seed)
    particles(im,scene,local,seed)
    # pigment granulation applied to all layers; fixed paper avoids flicker.
    a=np.asarray(im,dtype=np.float32);light=a.mean(axis=2)
    a+=grain[:,:,None]*(.73+(255-light)/115)[:,:,None]
    im=Image.fromarray(np.uint8(np.clip(a,0,255)))
    # slow camera easing / optical crop.
    cam=scene['camera'];z=lerp(cam['from'],cam['to'],smooth(local/dur))
    w,h=im.size;cw,ch=round(w/z),round(h/z);cx,cy=cam['focus'];left=int(clamp(cx*w/W-cw/2,0,w-cw));top=int(clamp(cy*h/H-ch/2,0,h-ch))
    return im.crop((left,top,left+cw,top+ch)).resize((w,h),Image.Resampling.BICUBIC)

def run(cmd):
    r=subprocess.run([str(x) for x in cmd],capture_output=True)
    if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-2500:])
def read_wave(path):
    with wave.open(str(path),'rb') as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate())!=(1,2,SR):raise ValueError('Unexpected WAV format')
        return np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768
def write_wave(path,arr):
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR);f.writeframes(np.int16(np.clip(arr,-.98,.98)*32767).tobytes())
def stamp(t):
    ms=round(t*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'
def audio(cfg,work,out,preview=False):
    n=round(cfg['duration']*SR);ts=np.arange(n,dtype=np.float64)/SR;rng=np.random.default_rng(cfg['seed'])
    voices={k:np.zeros(cfg['duration']*100+1,dtype=np.float32) for k in cfg['characters']}
    voice_mix=np.zeros(n,dtype=np.float32);cue_report=[];subtitles=[]
    for i,c in enumerate(cfg['dialogue_timeline'],1):
        dest=work/f'cue{i}.wav';maxsecs=c['max'];vconf=cfg['characters'][c['character']]['voice']
        if preview:
            # Explicit debug preview only, not spoken Hindi.
            v=np.zeros(round(maxsecs*.75*SR),dtype=np.float32)
            e=np.sin(np.linspace(0,math.pi,len(v)))**2
            v=(np.sin(np.arange(len(v))*2*np.pi*210/SR)*e*.005).astype(np.float32)
        else:
            if not shutil.which('espeak-ng'):raise RuntimeError('eSpeak NG is required for Hindi TTS (install espeak-ng)')
            raw=work/f'raw{i}.wav'
            # Input is text, not executable shell; voices vary by pitch, variant and tempo.
            run(['espeak-ng','-v','hi+'+vconf['variant'],'-p',vconf['pitch'],'-s',vconf['speed'],'-w',raw,c['text']])
            run(['ffmpeg','-y','-loglevel','error','-i',raw,'-ar',SR,'-ac',1,'-c:a','pcm_s16le',dest])
            v=read_wave(dest)
            if len(v)/SR>maxsecs:
                factor=len(v)/(SR*(maxsecs-.06))
                filters=[]
                while factor>2:filters.append('atempo=2');factor/=2
                filters.append(f'atempo={factor:.5f}')
                fit=work/f'fit{i}.wav'
                run(['ffmpeg','-y','-loglevel','error','-i',dest,'-af',','.join(filters),'-ar',SR,'-ac',1,fit]);v=read_wave(fit)
            if len(v)>round(maxsecs*SR):v=v[:round(maxsecs*SR)]
            peak=np.max(np.abs(v));v=v*.53/max(float(peak),.001)
        fade=min(240,len(v)//2);v[:fade]*=np.linspace(0,1,fade);v[-fade:]*=np.linspace(1,0,fade)
        start=round(c['absolute_at']*SR);end=min(n,start+len(v));v=v[:end-start];voice_mix[start:end]+=v
        # Waveform-envelope mouth animation; approximate speech synchronization, not phoneme alignment.
        count=len(v)//240
        if count:
            rms=np.sqrt(np.mean(v[:count*240].reshape(count,240)**2,axis=1));gain=np.quantile(rms,.90)
            e=np.clip(rms/max(.015,gain)*.9,0,1);e=np.convolve(e,[.15,.7,.15],mode='same')
            if preview:e=np.abs(np.sin(np.arange(count)*.27))*.73
            idx=round(c['absolute_at']*100);voices[c['character']][idx:idx+count]=e
        spoken=len(v)/SR
        cue_report.append({'actor':c['character'],'start':round(c['absolute_at'],2),'duration':round(spoken,3),'source':'debug-preview' if preview else 'espeak-ng/Hindi','mouth_envelope_samples':count})
        subtitles.extend([str(i),stamp(c['absolute_at'])+' --> '+stamp(c['absolute_at']+spoken),cfg['characters'][c['character']]['name']+': '+c['text'],''])
    # Original restrained score and wind/rain; ducked when speech is active.
    wind=np.convolve(rng.normal(0,1,n).astype(np.float32),np.ones(12)/12,mode='same')*.016
    bed=wind.astype(np.float32)
    for sc in cfg['scenes']:
        a=round(sc['start']*SR);b=round((sc['start']+sc['duration'])*SR)
        if sc['weather']=='rain':
            noise=rng.normal(0,.023,b-a).astype(np.float32);bed[a:b]+=noise
        freq= (196,293.66,392) if sc['mood']=='storm' else (261.63,392,523.25)
        for j,at in enumerate(np.arange(sc['start']+.2,sc['start']+sc['duration']-.2,2.1)):
            e=ts-at;attack=(1-np.exp(-np.maximum(e,0)*14))*np.exp(-np.maximum(e,0)*1.7)*(e>=0)
            bed+=(.022*attack*np.sin(2*np.pi*freq[j%3]*e)).astype(np.float32)
    active=np.abs(voice_mix)>.018
    # Smooth 250ms duck envelope, with short filter on low-rate activity.
    blocks=(n//240);act=active[:blocks*240].reshape(blocks,240).any(1).astype(np.float32)
    duck=np.clip(np.convolve(act,np.ones(25)/8,mode='same'),0,1)
    duck=np.interp(np.arange(n)/240,np.arange(blocks),duck)
    mixed=voice_mix+bed*(1-.68*duck)
    write_wave(out/'mix.wav',mixed)
    (out/'dialogue-hi.srt').write_text('\n'.join(subtitles),encoding='utf-8')
    (out/'speech-timing.json').write_text(json.dumps(cue_report,indent=2),encoding='utf-8')
    return voices

def main():
    p=argparse.ArgumentParser();p.add_argument('--story',default=ROOT/'story.json');p.add_argument('--output',default='output-v2');p.add_argument('--preview',action='store_true',help='debug voice envelope only (no speech)');p.add_argument('--still',type=float);a=p.parse_args()
    cfg=compile_story(a.story);out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
    w=cfg['width'];h=round(w*16/9/2)*2;size=(w,h)
    scenes=cfg['scenes'];grain=field_noise(w,h,cfg['seed']);backs=[paint_background(size,s,cfg['seed']+(i+1)*79) for i,s in enumerate(scenes)]
    if a.still is not None:
        i=next((i for i,s in enumerate(scenes) if s['start']<=a.still<s['start']+s['duration']),len(scenes)-1);s=scenes[i]
        im=draw_frame(s,cfg,a.still-s['start'],backs[i],grain,{},cfg['seed']+i);im.save(out/'still.png');return
    (out/'story-compiled.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')
    with tempfile.TemporaryDirectory(prefix='lwc-v2-') as tmp:
        work=Path(tmp);voices=audio(cfg,work,out,a.preview);video=work/'noaudio.mp4'
        ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{w}x{h}','-r',str(cfg['fps']),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p',str(video)],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            framecount=0
            for i,s in enumerate(scenes):
                print(f"Rendering scene {i+1}/{len(scenes)}: {s['id']}",flush=True)
                for j in range(s['duration']*cfg['fps']):
                    local=j/cfg['fps'];frame=draw_frame(s,cfg,local,backs[i],grain,voices,cfg['seed']+i)
                    ff.stdin.write(frame.tobytes());framecount+=1
                print(f'Rendered {framecount}/{cfg["duration"]*cfg["fps"]} frames',flush=True)
            ff.stdin.close();e=ff.stderr.read();code=ff.wait()
            if code:raise RuntimeError(e.decode(errors='replace'))
        except BaseException:
            ff.kill();ff.wait();raise
        final=out/'lost-lantern.mp4'
        run(['ffmpeg','-y','-loglevel','error','-i',video,'-i',out/'mix.wav','-i',out/'dialogue-hi.srt','-map','0:v','-map','1:a','-map','2:s','-c:v','copy','-af','loudnorm=I=-16:TP=-1.5:LRA=7','-ar','48000','-c:a','aac','-b:a','160k','-c:s','mov_text','-metadata:s:s:0','language=hin','-movflags','+faststart','-t',cfg['duration'],final])
    (out/'mix.wav').unlink()
    print(f'Finished {final}; scenes={len(scenes)}, speech={"preview" if a.preview else "Hindi"}',flush=True)

if __name__=='__main__':main()
