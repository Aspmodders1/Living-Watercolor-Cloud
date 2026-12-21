"""V18 production path: measured coverage, new whole-face expressions, audio clock.

Reuses trusted V17 data/phoneme QA. Original reference source never enters render.
"""
from pathlib import Path
import sys, math, json, wave, hashlib, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter1d
from cast_v18 import PaintedCast,old,W,H,SHAPES,REPO
from director import coverage,Shot
ROOT=Path(__file__).resolve().parent
SR=24000;FPS=30;OW,OH=720,1280;NAR='__narrator__'
def require(can,msg):
    if not can:raise ValueError(msg)
def build_timeline(plan,alignment):
    plan=old.load_plan(plan);cur=round(.035*SR);items=[];shots=[]
    ordinal=0
    for si,scene in enumerate(plan['scenes']):
        # Preserve audio samples and exact acoustic clock. No speed-up that would
        # invalidate phone positions; editorial speed is decoupled from voice.
        for ci,q in enumerate(scene['speech']):
            ident=f's{si+1}-{ci+1}';a=alignment[ident]
            require(not a.get('review_required',False),f'{ident}: alignment requires review')
            path=REPO/a['file'];audio=old.wav_read(path)
            require(len(audio)==a['samples'],f'{ident}: samples mismatch')
            if a.get('source_sha256'):require(hashlib.sha256(path.read_bytes()).hexdigest()==a['source_sha256'],f'{ident}: digest mismatch')
            track=old.Track(a['segments'],len(audio)) if q['speaker']!=NAR else None
            s=cur;e=s+len(audio);gap=round((.20 if ci<len(scene['speech'])-1 else .28)*SR)
            if si==len(plan['scenes'])-1 and ci==len(scene['speech'])-1:gap=round(.5*SR)
            # Existing single action must receive its whole cue duration.
            ss=coverage(scene,q,0 if ordinal==0 else s/SR,(e+gap)/SR,ordinal)
            items.append({'id':ident,'scene':scene,'cue':q,'start':s,'end':e,'audio':audio,'track':track,'shots':ss})
            shots.extend(ss);cur=e+gap;ordinal+=1
    # Keep a single continuous approved action shot across all cues in its scene.
    for scene in plan['scenes']:
        if scene.get('action') in ('walk','cup'):
            group=[a for a in items if a['scene'] is scene]
            one=Shot(group[0]['shots'][0].start,group[-1]['shots'][-1].end,'','action',group[0]['cue'].get('emotion','calm'),0.,0.)
            for a in group:a['shots']=[one]
    shots=list(dict.fromkeys(s for a in items for s in a['shots']))
    frames=math.ceil(cur*FPS/SR)
    voice=np.zeros(frames*SR//FPS,np.float32)
    for a in items:voice[a['start']:a['end']]=a['audio'].astype(np.float32)/32768.
    return items,shots,frames,voice
def music_and_mix(voice,items):
    """Original synthesized stereo underscore, phrase-dependent, never copied."""
    n=len(voice);t=np.arange(n,dtype=np.float32)/SR
    music=np.zeros((n,2),np.float32);fx=np.zeros_like(music)
    tense={'fear','worried','suspense','anger','serious'}
    sad={'sad','emotional'}
    def add(buf,start,y,pan):
        a=max(0,int(start));b=min(n,a+len(y));y=y[:b-a]
        if not len(y):return
        p=(pan+1)*np.pi/4
        buf[a:b,0]+=y*np.cos(p);buf[a:b,1]+=y*np.sin(p)
    # Harmonic changes based on cue-boundary emotion; gentle attack/release
    # prevent clicks; overlap notes across cuts. No regular tick under speech.
    for k,a in enumerate(items):
        emo=a['cue'].get('emotion','calm')
        start=max(0,a['start']-round(.16*SR));end=min(n,a['end']+round(.47*SR))
        u=np.arange(end-start,dtype=np.float32)/SR;d=len(u)/SR
        env=np.clip(u/.25,0,1)*np.clip((d-u)/.38,0,1)
        notes=(45,52,57,60) if emo in tense else (50,57,62,65) if emo in sad else (48,55,60,64)
        for j,note in enumerate(notes):
            fr=440*2**((note-69)/12)
            w=(np.sin(2*np.pi*fr*u)+.18*np.sin(2*np.pi*fr*2.005*u+.7)+.12*np.sin(2*np.pi*fr*.998*u-.2))*env
            add(music,start,w*(.018 if j<2 else .012),-.6+j*.4)
        if k==0 or emo in tense and (k==len(items)-1 or items[k-1]['cue'].get('emotion')!=emo):
            u=np.arange(round(.62*SR),dtype=np.float32)/SR
            hit=np.sin(2*np.pi*(52*u-1.5*(1-np.exp(-3*u))))*np.exp(-u*7)*(1-np.exp(-u*60))
            add(fx,start,hit*.047,0)
    duck=1-.43*np.clip(gaussian_filter1d(np.abs(voice),SR*.034)*9,0,1)
    music*=duck[:,None]
    # Speaker remains primary; score is audible at a bounded relative gain.
    vr=float(np.sqrt(np.mean(voice**2)));mr=float(np.sqrt(np.mean(music**2)))
    music*=np.clip(vr*.28/max(mr,1e-6),.65,2.25)
    fade=np.clip((len(t)/SR-t)/.24,0,1)
    mix=np.repeat(voice[:,None],2,axis=1)*.88+music+fx
    mix*=fade[:,None]
    gain=min(1.5,.91/max(float(np.max(np.abs(mix))),1e-6),.17/max(float(np.sqrt(np.mean(mix*mix))),1e-6))
    return mix*gain,{'music_rms':float(np.sqrt(np.mean(music**2))),'voice_rms':vr,'sample_peak':float(np.max(np.abs(mix*gain))),'rms_dbfs':20*math.log10(max(1e-8,float(np.sqrt(np.mean((mix*gain)**2)))))}
def subtitle_groups(item):
    # Cue-exact bounds, heuristic reading-time subdivisions; not forced
    # word-alignment. Group 3–5 words for mobile instead of long paragraphs.
    q=item['cue'];words=q['text'].split();parts=[]
    for i in range(0,len(words),4):parts.append(' '.join(words[i:i+4]))
    if len(parts)>1 and len(parts[-1].split())==1:
        tail=parts.pop();parts[-1]+=' '+tail
    weights=np.array([max(1,len(x.replace(' ',''))) for x in parts],float)
    times=np.r_[0,np.cumsum(weights)/weights.sum()];s=item['start'];e=item['end']
    return [(round(s+(e-s)*times[i]),round(s+(e-s)*times[i+1]),p,q['speaker']) for i,p in enumerate(parts)]
def caption(text,speaker):
    im=Image.new('RGBA',(OW,OH));d=ImageDraw.Draw(im)
    fontpath='/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf'
    try:font=ImageFont.truetype(fontpath,46,layout_engine=ImageFont.Layout.RAQM)
    except Exception:font=ImageFont.truetype(fontpath,42)
    words=text.split();lines=[];cur=''
    for w in words:
        q=(cur+' '+w).strip()
        if cur and d.textlength(q,font=font)>OW-100:lines.append(cur);cur=w
        else:cur=q
    if cur:lines.append(cur)
    # Neutral narrator vs warm human dialogue. No forced call-to-action.
    fill=(255,247,224,255) if speaker==NAR else (255,229,166,255)
    for i,line in enumerate(lines):
        yy=OH-184-(len(lines)-1-i)*57
        d.text((OW/2,yy),line,font=font,anchor='ms',stroke_width=4,stroke_fill=(12,12,15,255),fill=fill)
    return im
def render_story(plan,alignment,out,voices=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    items,shots,frames,voice=build_timeline(plan,alignment);mix,mixqa=music_and_mix(voice,items)
    audio=out/'story.wav'
    with wave.open(str(audio),'wb') as f:f.setnchannels(2);f.setsampwidth(2);f.setframerate(SR);f.writeframes(np.clip(mix*32767,-32768,32767).astype('<i2').tobytes())
    allcaps=[x for a in items for x in subtitle_groups(a)]
    layers={ (p,s):caption(p,s) for _,_,p,s in allcaps }
    cast=PaintedCast();vid=out/'Living-Watercolor-V18-Cinematic.mp4'
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{OW}x{OH}','-r','30','-i','-','-i',str(audio),'-c:v','libx264','-threads','4','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest',str(vid)]
    i=0;trace=[];last=None;counts={'dialogue':0,'narrator':0,'reaction':0,'rest':0}
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as ff:
        for j in range(frames):
            n=j*SR//FPS+SR//(2*FPS);t=n/SR
            while i+1<len(items) and n>=items[i+1]['start']:i+=1
            a=items[i];ss=a['shots'];shot=next((s for s in ss if s.start<=t<s.end),ss[-1])
            speaking=a['start']<=n<a['end'];who=a['cue']['speaker'] if speaking else None
            shape=a['track'].sample(n-a['start'])[2] if speaking and a['track'] else SHAPES['REST']
            counts['dialogue' if speaking and who!=NAR and shot.subject==who else 'narrator' if who==NAR else 'reaction' if speaking else 'rest']+=1
            if shot!=last:trace.append({'at':round(t,3),**shot.__dict__,'cue':a['id']});last=shot
            im=cast.shot(a['scene'],plan,shot,t,shape,who).resize((OW,OH),Image.Resampling.LANCZOS).convert('RGBA')
            c=next(((p,s) for b,e,p,s in allcaps if b<=n<e),None)
            if c:im.alpha_composite(layers[c])
            ff.stdin.write(im.convert('RGB').tobytes())
            if j%90==0:print(f'V18 {j}/{frames}',flush=True)
        ff.stdin.close();require(ff.wait()==0,'ffmpeg encoding failed')
    subprocess.run(['ffmpeg','-v','error','-i',str(vid),'-f','null','-'],check=True)
    q={'status':'PASS','renderer':'V18 reference-informed 2D whole-paint performance','frames':frames,'fps':FPS,'native_resolution':[W,H],'delivery_resolution':[OW,OH],'shot_trace':trace,'median_shot_seconds':float(np.median([s.duration for s in shots])),'hook_seconds':items[0]['end']/SR,'hook_warning':items[0]['end']/SR>3,'audio_roles':counts,'audio':mixqa,'voices':voices,'limitations':['2D whole-painted geometry, not 3D character reconstruction; expressions and gaze bounded approximations','No independently rigged full body or new props for general cast; existing walk/cup only','Caption subdivisions by reading length, not word-level forced alignment','Source reference artwork, voices, characters and shots not used']}
    (out/'QA.json').write_text(json.dumps(q,ensure_ascii=False,indent=2));(out/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2));return vid
def main():
    old.render_story=render_story
    old.main()
if __name__=='__main__':main()
