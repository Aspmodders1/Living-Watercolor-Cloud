"""Band Kamra — custom cinematic shot plan, real aligned voices, original score.
The existing V17 facial geometry is used on every speaking visible character.
Narration and a deliberately unseen speaker motivate painted cutaways."""
from pathlib import Path
import sys,json,math,wave,subprocess,hashlib,argparse
import numpy as np
from PIL import Image,ImageOps,ImageDraw,ImageFont,ImageFilter
from scipy.ndimage import gaussian_filter1d
ROOT=Path(__file__).resolve().parent;REPO=ROOT.parent
sys.path[:0]=[str(REPO/'hybrid-v17'),str(ROOT),str(REPO/'lip-sync')]
from cast_v17 import PaintedCast,SHAPES,W,H,CAT
from visemes import Track
from score import score,SR
FPS=30;OW,OH=720,1280
NAR='__narrator__'
def readwav(p):
    with wave.open(str(p),'rb') as f:
        assert (f.getnchannels(),f.getsampwidth(),f.getframerate())==(1,2,SR),p
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').copy()
def wavwrite(p,y):
    with wave.open(str(p),'wb') as f:
        f.setnchannels(1 if y.ndim==1 else y.shape[1]);f.setsampwidth(2);f.setframerate(SR)
        f.writeframes(np.clip(y*32767,-32768,32767).astype('<i2').tobytes())
def tempo(y,speed):
    if abs(speed-1)<.008:return y
    cmd=['ffmpeg','-v','error','-f','s16le','-ar',str(SR),'-ac','1','-i','pipe:0','-af',f'atempo={speed:.7f}','-f','s16le','-ar',str(SR),'-ac','1','pipe:1']
    return np.frombuffer(subprocess.check_output(cmd,input=y.tobytes()),'<i2').copy()
def scale_segments(segs,new_n,old_n):
    out=[];last=0
    for i,s in enumerate(segs):
        end=new_n if i==len(segs)-1 else min(new_n-(len(segs)-i-1),max(last+1,round(s['end_sample']*new_n/old_n)))
        out.append({**s,'start_sample':last,'end_sample':end});last=end
    return out
def load_voice(plan,voice_dir):
    voice_dir=Path(voice_dir);alignment=json.loads((voice_dir/'alignment.json').read_text())
    entries={q['id']:q for q in alignment['cues']};items=[]
    for i,sc in enumerate(plan['scenes']):
        for j,q in enumerate(sc['speech']):
            a=entries[f's{i+1}-{j+1}'];assert a['text']==q['text']
            if a.get('review_required'):
                # This actual alignment has a handful of weak constrained phones.
                # Keep the warning; hide the mouth during those intervals with
                # intentional listener/door coverage, not fabricated timings.
                assert a['id']=='s7-1' and a.get('mean_phone_posterior',0)>.8 and a.get('forced_candidate_stats',{}).get('low_evidence_fraction',1)<.15 and a.get('warnings')==['Some constrained phonemes have weak acoustic evidence']
            
            p=voice_dir/'voices'/Path(a['file']).name
            assert hashlib.sha256(p.read_bytes()).hexdigest()==a['source_sha256']
            y=readwav(p);assert len(y)==a['samples']
            items.append({'scene':i,'cue':q,'data':y,'segments':a['segments'],'id':a['id'],'voice':a['voice'],'alignment_review':a.get('review_required',False),'alignment_warnings':a.get('warnings',[])})
    return items
def timeline(items):
    # Natural pace first. Retime with pitch-preserving atempo only to give
    # a <=3 s hook and a compact ~60 s episode. The exact rescaled phone
    # boundaries use the actual produced sample count, not guessed durations.
    # Short, meaningful reaction beats; all have underscore and/or foley.
    # Preserve a brisk spoken pace. The raw narrator delivered about 190+
    # words/min; a tiny .95 timing correction remains conversational.
    gaps=[.14,.80,.45,1.0,.75,.70,.55,.60,1.40];lead=.035
    head=items[0];hook_n=len(head['data']);hook_speed=max(1.,hook_n/SR/2.70)
    bases=[hook_speed]+[.95 if a['cue']['speaker']==NAR else 1. for a in items[1:]]
    predicted=lead+sum(gaps)+sum(len(a['data'])/SR/f for a,f in zip(items,bases))
    if predicted>59.8:
        speed=min(1.28,(predicted-lead-sum(gaps)-hook_n/SR/hook_speed)/max(1.,59.8-lead-sum(gaps)-hook_n/SR/hook_speed))
        bases=[hook_speed]+[f*max(1.,speed) for f in bases[1:]]
    else:
        extra=max(0.,59.2-predicted)
        for i,w in [(1,.18),(3,.23),(4,.16),(5,.14),(7,.10),(8,.19)]:
            gaps[i]+=min(.9,extra*w)
    cursor=round(lead*SR);ret=[]
    for i,a in enumerate(items):
        old=len(a['data']);factor=bases[i]
        y=tempo(a['data'],factor)
        seg=scale_segments(a['segments'],len(y),old) if a['segments'] else []
        tr=Track(seg,len(y)) if seg else None
        n0=cursor;n1=cursor+len(y);cursor=n1+round(gaps[i]*SR)
        ret.append({**a,'start_sample':n0,'end_sample':n1,'start':n0/SR,'end':n1/SR,'data':y,'track':tr,'speed':factor})
    total=math.ceil(cursor*FPS/SR)/FPS
    voice=np.zeros(round(total*SR),np.float32)
    from scipy.signal import butter,sosfilt
    sos=butter(2,4200,fs=SR,output='sos')
    for a in ret:
        y=a['data'].astype(np.float32)/32768
        if a['cue']['speaker']=='papa':
            # Subtle muffled doorway sound, with short reflection, applied
            # to both unseen lines. No change to words or visual speech clock.
            wet=sosfilt(sos,y).astype(np.float32)
            y=.72*y+.27*wet
            delay=round(.045*SR);y[delay:]+=.085*wet[:-delay]
        voice[a['start_sample']:a['end_sample']]=y
    return ret,total,voice
def chunks(text):
    words=text.split();parts=[];part=[]
    for w in words:
        part.append(w)
        if len(part)>=5 or len(part)>=3 and w.endswith(('।','!','?')):
            parts.append(' '.join(part));part=[]
    if part:parts.append(' '.join(part))
    if len(parts)>1 and len(parts[-1].split())==1:
        tail=parts.pop();parts[-1]+=' '+tail
    return parts
def captions(a):
    parts=chunks(a['cue']['text']);lens=np.array([max(1,len(p.replace(' ',''))) for p in parts],float);edges=np.r_[0,np.cumsum(lens)/lens.sum()]
    return [(a['start']+(a['end']-a['start'])*edges[i],a['start']+(a['end']-a['start'])*edges[i+1],p) for i,p in enumerate(parts)]
def wrap(d,text,font,maxw):
    rs=[];cur=''
    for w in text.split():
        x=(cur+' '+w).strip()
        if cur and d.textlength(x,font=font,language='hi')>maxw:rs.append(cur);cur=w
        else:cur=x
    if cur:rs.append(cur)
    return rs
def subtitle_layer(text):
    im=Image.new('RGBA',(OW,OH));d=ImageDraw.Draw(im)
    p='/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf'
    font=ImageFont.truetype(p,43,layout_engine=ImageFont.Layout.RAQM);rs=wrap(d,text,font,OW-90)
    if len(rs)>2:
        font=ImageFont.truetype(p,37,layout_engine=ImageFont.Layout.RAQM);rs=wrap(d,text,font,OW-75)
    line=55;bottom=OH-156
    for i,r in enumerate(rs):
        yy=bottom-(len(rs)-1-i)*line
        d.text((OW//2,yy),r,font=font,fill=(255,249,230,255),stroke_width=3,stroke_fill=(26,17,13,235),anchor='ms',language='hi')
    return im
def drift(im,t,d,zoom0=1.,zoom1=1.08,panx=0.,pany=0.):
    u=min(1.,max(0.,t/max(.25,d)));u=u*u*(3-2*u)
    z=zoom0+(zoom1-zoom0)*u
    ww=max(W,round(W*z));hh=max(H,round(H*z))
    r=im.resize((ww,hh),Image.Resampling.BICUBIC)
    x=max(0,min(ww-W,round((ww-W)*(.5+panx*(u-.5)))));y=max(0,min(hh-H,round((hh-H)*(.5+pany*(u-.5)))))
    return r.crop((x,y,x+W,y+H))
class Film:
    def __init__(self,art):
        self.engine=PaintedCast();self.actors={'tara':'girl','maa':'mother','papa':'father'}
        self.art={k:ImageOps.fit(Image.open(Path(art)/f'{k}.webp').convert('RGB'),(W,H),method=Image.Resampling.LANCZOS) for k in ['memory','photo','door','latch']}
        self.bg=self.art['door'];self.engine.bg['home']=self.bg;yy,xx=np.mgrid[:H,:W].astype(np.float32)
        self.vignette=np.clip(1-.17*((xx-W*.5)/(W*.7))**2-.14*((yy-H*.47)/(H*.8))**2,.69,1.)
        self.lamp=np.exp(-((xx-W*.13)/(W*.48))**2-((yy-H*.55)/(H*.62))**2)
    def night(self,im,t,subtle=1.):
        a=np.asarray(im.convert('RGB'),np.float32)
        # Warm lamp on skin, deeper blue shadows; brightness supports mobile.
        cold=np.array([.77,.77,.88],np.float32);warm=np.array([1.01,.91,.77],np.float32)
        glow=(.72+.025*math.sin(t*7.1)+.015*math.sin(t*12.5))*self.lamp
        g=cold+(warm-cold)*glow[:,:,None]
        return Image.fromarray(np.uint8(np.clip(a*g*self.vignette[:,:,None]*subtle,0,255)))
    def face(self,who,local,shape=SHAPES['REST'],emotion='worried',d=3,zoom0=1.01,zoom1=1.065):
        p=self.engine.portrait(self.actors[who],self.bg,local,shape,emotion)
        return self.night(drift(p,local,d,zoom0,zoom1,pany=-.25),local)
    def wide(self,local,d):
        plan={'cast':[{'id':'tara','design':'girl'},{'id':'maa','design':'mother'}]}
        sc={'location':'home','cast':['tara','maa'],'shot':'wide','time':'day'}
        im=self.engine.frame(sc,plan,local)
        return self.night(drift(im,local,d,1.05,1.16,panx=.45),local)
    def insert(self,k,local,d):
        source=self.art[k]
        if k=='memory':
            # Continuous tiny breathing/weight-shift in the embracing pair;
            # no separating or redrawing limbs. A little background wind.
            mesh=[];step=48
            def sample(x,y):
                cx=(x-W*.48)/(W*.44);cy=(y-H*.47)/(H*.43)
                subject=math.exp(-(cx*cx+cy*cy)*1.4)
                anch=min(1.,max(0.,(H-y)/(H*.20)))
                foliage=math.exp(-((y-H*.07)/(H*.12))**2)
                dx=1.7*math.sin(local*1.8+.2)*subject*anch+1.2*math.sin(local*2.4+x*.018)*foliage
                dy=.9*math.sin(local*1.8)*subject*anch
                return x+dx,y+dy
            for y in range(0,H,step):
                y1=min(H,y+step)
                for x in range(0,W,step):
                    x1=min(W,x+step);mesh.append(((x,y,x1,y1),(*sample(x,y),*sample(x,y1),*sample(x1,y1),*sample(x1,y))))
            source=source.transform((W,H),Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
        im=drift(source,local,d,1.02,1.12 if k!='latch' else 1.18,panx=.6 if k in ('memory','photo') else -.35,pany=.25)
        if k in ('door','latch','photo'):
            # Existing painted illumination is preserved; subtle lamp flutter.
            a=np.asarray(im,np.float32);v=1+.026*math.sin(local*6.8)+.013*math.sin(local*11.2)
            return Image.fromarray(np.uint8(np.clip(a*v*(self.vignette[:,:,None] if k!='photo' else 1),0,255)))
        return im
    def shot(self,a,index,t):
        # Each scene is cut on its own beat. Narration never animates a
        # character's mouth; the voice behind the door stays off-screen.
        d=a['end']-a['start'];u=np.clip(t/max(d,.001),0,.999);n=round(t*SR)
        shape=a['track'].sample(n)[2] if a['track'] and 0<=n<len(a['data']) else SHAPES['REST']
        if index==0:return self.face('tara',t,shape,'excited',d,1.01,1.15),'hook'
        if index==1:
            if u<.47:return self.insert('memory',t,d*.47),'memory'
            if u<.77:return self.insert('photo',t-d*.47,d*.30),'photo'
            return self.face('tara',t-d*.77,emotion='sad',d=d*.23,zoom0=1.05,zoom1=1.13),'waiting reaction'
        if index==2:return self.face('maa',t,shape,'worried',d,1.0,1.06),'mother warning'
        if index==3:
            if u<.33:return self.insert('door',t,d*.33),'closed door'
            if u<.70:return self.face('tara',t-d*.33,emotion='curious',d=d*.37,zoom0=1.03,zoom1=1.1),'listening'
            return self.insert('latch',t-d*.70,d*.30),'latch'
        if index==4:
            if u<.56:return self.insert('door',t,d*.56),'unseen father voice'
            return self.face('tara',t-d*.56,emotion='wonder',d=d*.44,zoom0=1.04,zoom1=1.13),'recognition'
        if index==5:
            if u<.39:return self.face('tara',t,emotion='sad',d=d*.39,zoom0=1.0,zoom1=1.10),'emotional reaction'
            if u<.73:return self.wide(t-d*.39,d*.34),'mother and child'
            return self.face('maa',t-d*.73,emotion='fear',d=d*.27,zoom0=1.05,zoom1=1.15),'mother alarm'
        if index==6:
            if a.get('alignment_review'):
                if u<.31:return self.face('tara',t,emotion='fear',d=d*.31,zoom0=1.05,zoom1=1.12),'warning—listener'
                if u<.48:return self.face('maa',t,shape,'fear',d,1.03,1.13),'warning—mother'
                if u<.79:return self.insert('latch',t-d*.48,d*.31),'warning—door'
                return self.face('maa',t,shape,'fear',d,1.03,1.13),'warning—mother'
            return self.face('maa',t,shape,'fear',d,1.03,1.13),'warning'
        if index==7:
            if u<.55:return self.insert('latch',t,d*.55),'door gap'
            return self.face('tara',t-d*.55,emotion='fear',d=d*.45,zoom0=1.02,zoom1=1.12),'freeze'
        # Final line: no reveal of the voice's owner. A reaction cut makes
        # the audience question the mother's identity.
        if u<.34:return self.insert('door',t,d*.34),'voice beyond door'
        if u<.72:return self.face('tara',t-d*.34,emotion='fear',d=d*.38,zoom0=1.08,zoom1=1.17),'daughter shocked'
        return self.face('maa',t-d*.72,emotion='serious',d=d*.28+.95,zoom0=1.10,zoom1=1.23),'cliffhanger'
def run(voice_dir,art,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);plan=json.loads((ROOT/'plan.json').read_text())
    items=load_voice(plan,voice_dir);cues,total,voice=timeline(items)
    m,fx=score(total,cues,voice);stereo=np.repeat(voice[:,None],2,axis=1)*.87+1.55*m+1.10*fx
    # Soft peak guard preserves dynamics; no hard clipping or crunchy ticks.
    peak=float(np.max(np.abs(stereo)));rms=float(np.sqrt(np.mean(stereo*stereo)));gain=min(1.55,.94/max(peak,1e-6),.135/max(rms,1e-6));stereo*=gain
    wavwrite(out/'film-mix.wav',stereo)
    wavwrite(out/'voice-only.wav',voice)
    caps=[c for a in cues for c in captions(a)];layers={p:subtitle_layer(p) for _,_,p in caps}
    f=Film(art);vid=out/'Band-Kamra-Part-1.mp4';frames=round(total*FPS);trace=[];last=None
    ff=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{OW}x{OH}','-r','30','-i','-','-i',str(out/'film-mix.wav'),'-c:v','libx264','-threads','4','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest',str(vid)]
    ends=[a['end'] for a in cues]
    with subprocess.Popen(ff,stdin=subprocess.PIPE) as pr:
        for j in range(frames):
            t=(j+.5)/FPS;i=min(int(np.searchsorted(ends,t,side='right')),len(cues)-1)
            # Hold preceding reaction in tiny inter-cue gaps; start next on speech.
            if t<cues[i]['start'] and i:i-=1
            a=cues[i];local=max(0,t-a['start']);im,label=f.shot(a,i,local)
            if label!=last:trace.append({'t':round(t,3),'shot':label,'cue':a['id']});last=label
            frame=im.resize((OW,OH),Image.Resampling.LANCZOS).convert('RGBA')
            cap=next((p for s,e,p in caps if s<=t<e),None)
            if cap:frame.alpha_composite(layers[cap])
            # End on the face, then a very fast blackout only after the last
            # sentence. No "comment part 2" or forced engagement card.
            if t>total-.18:
                alpha=int(255*np.clip((t-total+.18)/.18,0,1));frame.alpha_composite(Image.new('RGBA',frame.size,(0,0,0,alpha)))
            pr.stdin.write(frame.convert('RGB').tobytes())
            if j%150==0:print('Render',j,'/',frames,flush=True)
        pr.stdin.close();assert pr.wait()==0
    subprocess.run(['ffmpeg','-v','error','-i',str(vid),'-f','null','-'],check=True)
    qa={'duration':total,'frames':frames,'fps':FPS,'resolution':[OW,OH],'hook_seconds':cues[0]['end'],'cues':[{'id':a['id'],'speaker':a['cue']['speaker'],'text':a['cue']['text'],'start':a['start'],'end':a['end'],'speed':a['speed'],'voice':a['voice'],'alignment_warning':a.get('alignment_warnings',[])} for a in cues],'shot_trace':trace,'music_rms':float(1.55*np.sqrt(np.mean(m*m))),'voice_rms':float(np.sqrt(np.mean(voice*voice))),'audio_peak':float(np.max(np.abs(stereo))),'source':'V17 painted animation, original composed score, original painted story cutaways, eight screened Google Hindi voices/cues plus one offline Vachik warning'}
    (out/'film-QA.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2));print(vid,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--voice',required=True);p.add_argument('--art',required=True);p.add_argument('--out',required=True);a=p.parse_args();run(a.voice,a.art,a.out)
