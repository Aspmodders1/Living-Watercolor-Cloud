#!/usr/bin/env python3
"""Full story pipeline: exact PCM clock -> acoustic morphs -> performed shots -> mixed movie."""
import argparse,bisect,hashlib,json,math,sys,subprocess,tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.signal import correlate
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab')]
from compile_story import compile_story
from story_render import paint_background,field_noise,lantern,particles,stamp
from scene_bridge import SpeakerTimeline
from quality import wav_read,wav_save,invoke
from visemes import classify
from actor import paint
from motion import Director,clamp,ease,lerp,pulse
RATE=24000

def read_json(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def dump(path,v):Path(path).write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def schedule(cfg,alignment,blocking):
    """Match each script cue exactly; never clip, time stretch or overlap voices."""
    if alignment['clock_hz']!=RATE:raise ValueError('Alignment clock mismatch')
    source=alignment['cues'];idx=0;cursor=0;allrows=[]
    for sc in cfg['scenes']:
        sc['start_sample']=cursor;end=0;rows=[]
        for cue in sorted(sc['dialogue'],key=lambda c:c['at']):
            c=source[idx];idx+=1
            if (c['scene_id'],c['character'],c['text'])!=(sc['id'],cue['character'],cue['text']):raise ValueError('Alignment does not match story')
            p=(ROOT/c['file']).resolve()
            if not p.is_relative_to(ROOT):raise ValueError('Audio must be in repository')
            if hashlib.sha256(p.read_bytes()).hexdigest()!=c['source_sha256']:raise ValueError('Voice changed after alignment')
            x,sr=wav_read(p)
            if sr!=RATE or len(x)!=c['samples']:raise ValueError('Audio clock mismatch')
            start=max(round(cue['at']*RATE),end+round(.20*RATE) if rows else 0);end=start+len(x)
            # Smoothed actual energy is just for performance gestures, never for mouth shape.
            n=math.ceil(len(x)/240);xx=np.pad(x,(0,n*240-len(x))).reshape(n,240)
            rms=np.sqrt(np.mean(xx**2,axis=1));energy=np.clip(np.convolve(rms,np.ones(7)/7,mode='same')/max(.02,float(np.quantile(rms,.90))),0,1)
            r={**c,'start_sample':cursor+start,'end_sample':cursor+end,'local_start':start/RATE,'local_end':end/RATE,
               'gesture':blocking['gestures'].get(c['id'],'question'),'energy':energy,'wave':x}
            rows.append(r);allrows.append(r)
        fps=cfg['fps'];duration=max(sc['duration'],math.ceil((end/RATE+.30)*fps)/fps)
        sc['duration']=duration;sc['frames']=round(duration*fps);sc['samples']=sc['frames']*(RATE//fps)
        sc['rows']=rows;cursor+=sc['samples']
    if idx!=len(source):raise ValueError('Unexpected extra voice cue')
    if cursor>RATE*90:raise ValueError('Expanded story exceeds 90-second limit')
    return allrows,cursor

def camera(im,sc,director,t):
    w,h=im.size;u=ease(t/sc['duration']);cam=sc['camera'];z=(1-u)*cam['from']+u*cam['to'];cx,cy=cam['focus']
    # Ease toward a speaker in quiet-to-speaking lead-in, retain contextual framing.
    for r in sc['rows']:
        amount=pulse(t,r['local_start']-.65,r['local_end']+.65,.65)
        if not amount:continue
        moving=director.gaits[r['character']].sample(t)
        x,y,scale=moving['root'];base=.20 if sc['location']=='bridge' or moving['speed']>.2 else .66
        if r['id'] in ('06','11','03'):base=.82
        q=amount*base
        z+=.65*q;cx=(1-q*.55)*cx+q*.55*x;cy=(1-q*.65)*cy+q*.65*(y-205*scale)
    cw,ch=round(w/z),round(h/z)
    left=int(clamp(cx*w/720-cw/2,0,w-cw));top=int(clamp(cy*h/1280-ch/2,0,h-ch))
    return im.crop((left,top,left+cw,top+ch)).resize((w,h),Image.Resampling.BICUBIC)

def render_sample(sc,cfg,director,t,center,background,grain,timeline):
    im=background.copy();states={}
    for a in sc['cast']:
        cid=a['character'];_,v,m=timeline.sample(cid,center);states[cid]=director.sample(cid,t,center,m,v)
    for cid,pose in sorted(states.items(),key=lambda it:it[1]['root'][1]):
        hold=sc.get('prop',{}).get('owner')==cid
        hand,z,wrists=paint(im,cfg['characters'][cid],pose,cfg['seed']+sum(map(ord,cid)),hold)
        if hold:
            glow=sc['prop']['glow'];q=ease(t/sc['duration'])
            lantern(im,hand,z,glow[0]*(1-q)+glow[1]*q,t,cfg['seed'])
    particles(im,sc,t,cfg['seed'])
    a=np.asarray(im,dtype=np.float32);light=a.mean(axis=2);a+=grain[:,:,None]*(.73+(255-light)/115)[:,:,None]
    return camera(Image.fromarray(np.uint8(np.clip(a,0,255))),sc,director,t),states

def transition(previous,current,u,style,grain):
    if previous is None or u>=1:return current
    a=np.asarray(previous,dtype=np.float32);b=np.asarray(current,dtype=np.float32)
    h,w=grain.shape;yy,xx=np.mgrid[:h,:w];q=ease(u)
    # Paper-locked organic thresholds with a feathered edge instead of a hard slide.
    noise=grain/max(1.,float(np.max(abs(grain))))*.065
    if style=='water-bleed':
        field=np.sqrt(((xx/w-.48)*.9)**2+((yy/h-.48)*.7)**2)/.75+noise
    elif style=='charcoal-wipe':field=xx/w*.88+yy/h*.12+noise
    else:field=xx/w*.56+(1-yy/h)*.44+noise
    alpha=np.clip((q*1.2-.1-field)/.13+.5,0,1)
    return Image.fromarray(np.uint8(np.clip(a*(1-alpha[:,:,None])+b*alpha[:,:,None],0,255)))

def mix_audio(cfg,rows,n,directors,out):
    voice=np.zeros(n,np.float32);bed=np.zeros(n,np.float32);rng=np.random.default_rng(cfg['seed']);sub=[]
    for i,r in enumerate(rows,1):
        voice[r['start_sample']:r['end_sample']]=r['wave']
        sub.extend([str(i),stamp(r['start_sample']/RATE)+' --> '+stamp(r['end_sample']/RATE),
                    cfg['characters'][r['character']]['name']+': '+r['text'],''])
    for sc,director in zip(cfg['scenes'],directors):
        a=sc['start_sample'];nn=sc['samples'];t=np.arange(nn)/RATE
        wind=np.convolve(rng.standard_normal(nn).astype(np.float32),np.ones(50)/50,'same')*.027
        local=wind.astype(np.float32)
        if sc['weather']=='rain':
            local+=rng.normal(0,.010,nn).astype(np.float32)
        notes=(196.,233.08,293.66) if sc['mood']=='storm' else (261.63,329.63,392.)
        # Original subdued instrumental tones, with gentle attack/release.
        for j,at in enumerate(np.arange(.15,sc['duration']-.2,2.35)):
            d=t-at;v=np.maximum(d,0);env=(1-np.exp(-v*6))*np.exp(-v*.85)*(d>=0)
            f=notes[j%3];local+=(.009*env*(np.sin(2*np.pi*f*d)+.18*np.sin(4*np.pi*f*d))).astype(np.float32)
        # Footfalls align to actual planted-foot step end, not a metronome.
        for gait in director.gaits.values():
            for events in gait.events.values():
                for _,end,_ in events:
                    lo,hi=0.,gait.end
                    for _ in range(25):
                        mid=(lo+hi)/2
                        if gait.root(mid)[1]<end:lo=mid
                        else:hi=mid
                    j=round(hi*RATE);length=min(round(.09*RATE),nn-j)
                    if length<=0:continue
                    q=np.arange(length)/RATE
                    local[j:j+length]+=(.025*np.exp(-q*48)*(np.sin(2*np.pi*93*q)+.25*rng.standard_normal(length))).astype(np.float32)
        fade=min(1920,nn//2);local[:fade]*=np.linspace(0,1,fade);local[-fade:]*=np.linspace(1,0,fade)
        bed[a:a+nn]=local
    # Smooth activity-controlled 8 dB attenuation, independent of dialogue waveform gain.
    active=np.zeros(n//240+1,np.float32)
    for r in rows:active[r['start_sample']//240:math.ceil(r['end_sample']/240)]=1
    duck=np.convolve(active,np.ones(25)/25,'same')
    duck=np.interp(np.arange(n)/240,np.arange(len(duck)),duck)
    bed*=1-(1-10**(-8/20))*duck
    mix=voice+bed;gain=min(1.,.98/max(.001,float(np.max(abs(mix)))))
    wav_save(out/'mix.wav',mix*gain,RATE)
    (out/'dialogue-hi.srt').write_text('\n'.join(sub),encoding='utf-8')
    return gain,{'duck_db':8,'global_gain':gain,'voice_rms_dbfs':round(20*math.log10(max(1e-8,np.sqrt(np.mean(voice**2)))),2),'bed_rms_dbfs':round(20*math.log10(max(1e-8,np.sqrt(np.mean(bed**2)))),2),'peak_dbfs':round(20*math.log10(max(1e-8,np.max(abs(mix*gain)))),2)}

def verify_clock(path,rows,n,fps,out):
    decoded=out/'decoded.wav';invoke(['ffmpeg','-y','-loglevel','error','-i',path,'-vn','-ar',str(RATE),'-ac','1','-c:a','pcm_s16le',decoded])
    y,_=wav_read(decoded);results=[]
    for r in rows:
        x=r['wave'];start=r['start_sample'];a=max(0,start-2400);b=min(len(y),start+len(x)+2400)
        corr=correlate(y[a:b],x,mode='valid',method='fft');best=int(np.argmax(corr));z=y[a+best:a+best+len(x)]
        results.append({'id':r['id'],'lag_samples':a+best-start,'correlation':round(float(np.dot(x,z)/max(1e-9,np.linalg.norm(x)*np.linalg.norm(z))),5)})
    decoded.unlink()
    return results

def main():
    p=argparse.ArgumentParser();p.add_argument('--story',type=Path,default=ROOT/'v2/story.json');p.add_argument('--alignment',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--width',type=int,choices=[360,540,720],default=540);p.add_argument('--fps',type=int,choices=[24,30],default=30);p.add_argument('--samples',type=int,choices=[1,2,4],default=2);a=p.parse_args()
    out=a.out;out.mkdir(parents=True,exist_ok=True);cfg=compile_story(a.story);cfg['fps']=a.fps;w=a.width;h=round(w*16/9/2)*2
    blocking=read_json(ROOT/'v3/blocking.json');alignment=read_json(a.alignment);rows,n=schedule(cfg,alignment,blocking)
    timeline=SpeakerTimeline(rows);spf=RATE//a.fps;directors=[Director(sc,sc['rows'],cfg['characters'],cfg['seed']+i,blocking['scenes'].get(sc['id'])) for i,sc in enumerate(cfg['scenes'])]
    gain,mixqa=mix_audio(cfg,rows,n,directors,out)
    # Audit at 120 Hz: planted foot contacts, joint reach, unique active speaker.
    maxerr=0.;maxslip=0.;motion_checks=0
    for sc,d in zip(cfg['scenes'],directors):
        for gait in d.gaits.values():
            prev=None
            for j in range(round(sc['duration']*120)+1):
                t=j/120;g=gait.sample(t)
                for side,v in g['legs'].items():
                    maxerr=max(maxerr,v['reach_error'])
                    if prev and v['planted'] and prev['legs'][side]['planted']:
                        # A newly landed foot anchors at the new target; continuous planted contacts cannot slide.
                        if math.dist(v['target_world'],prev['legs'][side]['target_world'])<1e-6:
                            maxslip=max(maxslip,math.dist(v['world'],prev['legs'][side]['world']))
                    motion_checks+=1
                prev=g
    if maxerr>1.0 or maxslip>.25:raise ValueError(f'Foot rig QA failed: reach {maxerr}, slip {maxslip}')
    grain=field_noise(w,h,cfg['seed']);video=out/'silent.mp4'
    p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{w}x{h}','-r',str(a.fps),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',str(video)],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
    trace=[];previous=None;frames=0;seen={r['id']:set() for r in rows};styles=['water-bleed','wind-sweep','charcoal-wipe','water-bleed','wind-sweep']
    try:
        for i,(sc,d) in enumerate(zip(cfg['scenes'],directors)):
            bg=paint_background((w,h),sc,cfg['seed']+79*(i+1))
            print(f"Scene {i+1}/{len(cfg['scenes'])}: {sc['id']}, {sc['frames']} frames",flush=True)
            for j in range(sc['frames']):
                t=(j+.5)/a.fps;center=sc['start_sample']+j*spf+spf//2;acc=None
                for k in range(a.samples):
                    # Mouth state stays at delivered-frame centre: retain closures; body gets shutter sampling.
                    offset=((k+.5)/a.samples-.5)*.55/a.fps
                    image,states=render_sample(sc,cfg,d,clamp(t+offset,0,sc['duration']),center,bg,grain,timeline)
                    rgb=np.asarray(image,dtype=np.float32)
                    acc=rgb if acc is None else acc+rgb
                frame=Image.fromarray(np.uint8(np.clip(acc/a.samples,0,255)))
                if i and t<.30:
                    frame=transition(previous,frame,t/.30,styles[(i-1)%len(styles)],grain)
                active=[r for r in sc['rows'] if r['start_sample']<=center<r['end_sample']]
                if len(active)>1:raise ValueError('Overlapping speaker')
                for cid,st in states.items():
                    if not any(r['character']==cid for r in active) and st['viseme']!='REST':raise ValueError('Non-speaker mouth moved')
                for r in active:
                    rel=center-r['start_sample'];ix=bisect.bisect_right([s['end_sample'] for s in r['segments']],rel)
                    seen[r['id']].add(ix)
                trace.append({'frame':frames,'sample':center,'scene':sc['id'],'active':[r['character'] for r in active],
                              'visemes':{k:v['viseme'] for k,v in states.items()},'jaw':{k:round(v['jaw'],3) for k,v in states.items()}})
                p.stdin.write(frame.tobytes());frames+=1
            previous=frame.copy()
        p.stdin.close();err=p.stderr.read()
        if p.wait():raise RuntimeError(err.decode(errors='replace'))
    except BaseException:p.kill();p.wait();raise
    final=out/'living-watercolor-v3.mp4'
    invoke(['ffmpeg','-y','-loglevel','error','-i',video,'-i',out/'mix.wav','-i',out/'dialogue-hi.srt','-map','0:v','-map','1:a','-map','2:s','-c:v','copy','-c:a','aac','-b:a','160k','-c:s','mov_text','-metadata:s:s:0','language=hin','-movflags','+faststart',final])
    lags=verify_clock(final,rows,n,a.fps,out);coverage=[]
    for r in rows:
        phones=[(i,s) for i,s in enumerate(r['segments']) if s['phone']!='REST']
        longer=[i for i,s in phones if s['end_sample']-s['start_sample']>=spf]
        missed=[i for i in longer if i not in seen[r['id']]]
        coverage.append({'id':r['id'],'phones':len(phones),'covered':sum(i in seen[r['id']] for i,s in phones),'long_phones':len(longer),'missing_long':missed,
          'alignment_mode':r['alignment_mode'],'review_required':r['review_required'],'phone_disagreement':r['script_phone_disagreement']})
    unmapped=sorted({s['phone'] for r in rows for s in r['segments'] if classify(s['phone'])=='GENERIC'})
    qa={'status':'PASS','scenes':len(cfg['scenes']),'duration_s':n/RATE,'resolution':[w,h],'fps':a.fps,'frames':frames,'shutter_samples':a.samples,
        'motion_qa_hz':120,'leg_samples_checked':motion_checks,'max_leg_reach_error_world':round(maxerr,6),'max_planted_slip_world':round(maxslip,6),
        'speaker_isolation_frames':len(trace),'voice_cues':len(rows),'audio_clock':lags,'mix':mixqa,'phoneme_coverage':coverage,'unmapped_phones':unmapped,
        'human_alignment_review_required':[r['id'] for r in rows if r['review_required']],'source_hashes':{r['id']:r['source_sha256'] for r in rows}}
    if frames*spf!=n or any(abs(x['lag_samples'])>spf or x['correlation']<.93 for x in lags) or any(q['missing_long'] for q in coverage):qa['status']='FAIL'
    dump(out/'performance-QA.json',qa);dump(out/'frame-trace.json',trace)
    dump(out/'effective-timeline.json',{'scenes':[{'id':sc['id'],'start_sample':sc['start_sample'],'frames':sc['frames'],'duration':sc['duration']} for sc in cfg['scenes']],
        'cues':[{k:r[k] for k in ('id','character','scene_id','text','start_sample','end_sample','source_sha256','gesture')} for r in rows]})
    video.unlink();(out/'mix.wav').unlink()
    print(json.dumps(qa,ensure_ascii=False,indent=2),flush=True)
    if qa['status']!='PASS':raise RuntimeError('Performance QA failed')
if __name__=='__main__':main()
