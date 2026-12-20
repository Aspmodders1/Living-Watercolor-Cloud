"""V8 renderer, derived from the V7 cinematic pipeline; off-screen narrator isolation.
Only explicit render modes call this module's render() function.
"""
import bisect,json,math,sys,subprocess,wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'cinema-v7'),str(ROOT/'motion-v6'),str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab'),str(ROOT)]
import numpy as np
from PIL import Image
from story import compile_chapter
from storytelling import validate_story,cues,role
from speech_clock import schedule,validate_alignment
from render_v6 import CheckedDirector as ActionDirector,paint_stage
from visual import background,lighting,particles
from story_render import field_noise,stamp
from pipeline import RATE,read_json,dump,invoke
from render_cast import mux_master
from scene_bridge import SpeakerTimeline
from motion import clamp
from continuity import Continuity
from framing import CameraTrack
from transitions import choose,blend
from soundstage import mix

def render_frame(sc,cfg,d,t,center,bg,grain,timeline,track):
    im=bg.copy();states,hands,err=paint_stage(im,sc,d,t,center,timeline,cfg['seed'])
    particles(im,sc,t,cfg['seed']);lighting(im,sc,t)
    arr=np.asarray(im,dtype=np.float32);light=arr.mean(axis=2);arr+=grain[:,:,None]*(.73+(255-light)/115)[:,:,None]
    im,mode=track.paint(Image.fromarray(np.uint8(np.clip(arr,0,255))),t)
    return im,states,hands,mode,err

def render(raw,catalog_path,alignment,out,width=None,samples=1):
    speech_reports=[];speech_trace=[];ledger=Continuity(raw,catalog_path);edits=[];camera_reports=[];sound_reports=[];previous_scene=None;groups=validate_story(raw);fps=raw['fps'];spf=RATE//fps;w=width or raw['width'];h=round(w*16/9/2)*2
    grain=field_noise(w,h,raw['seed']);out.mkdir(parents=True,exist_ok=True);work=out/'work';work.mkdir(exist_ok=True)
    allrows=[];chapter_meta=[];trace=[];videos=[];total=0;frames=0;subs=[];identities={};phone_seen={};cue_meta=[];prev=None;actions=set();modes=set();maxerr=0.;contacts=[];air=0.;still=0
    # Prevalidate global cue identity; every supplied recording must be consumed exactly once.
    wanted=[(q['id'],s['id'],q['character'],q['text']) for s in raw['scenes'] for q in cues(s)]
    actual=[(c['id'],c['scene_id'],c['character'],c['text']) for c in alignment['cues']]
    if wanted!=actual:raise ValueError('Alignment does not match story exactly')
    for idx,group in enumerate(groups):
        ch=work/f'chapter-{idx:03d}';ch.mkdir(exist_ok=True);cfg,b=compile_chapter(raw,group,catalog_path)
        selected={s['id'] for s in group};al={**alignment,'cues':[c for c in alignment['cues'] if c['scene_id'] in selected]}
        validate_alignment(cfg,al);rows,n,clock=schedule(cfg,al,b,'narrator' in raw);speech_reports.append(clock)
        if total+n>1800*RATE:raise ValueError('Expanded audio exceeds 30 minute cap')
        timeline=SpeakerTimeline([r for r in rows if role(r)=='character']);ds=[ActionDirector(sc,sc['rows'],cfg['characters'],cfg['seed']+idx*17+i) for i,sc in enumerate(cfg['scenes'])]
        _,sound_report=mix(cfg,rows,n,ds,ch);sound_reports.append(sound_report)
        video=ch/'silent.mp4';videos.append(video)
        ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{w}x{h}','-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',str(video)],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
        seen={r['id']:set() for r in rows};start_frame=frames
        try:
            for sc,d in zip(cfg['scenes'],ds):
                print(f'Chapter {idx+1}/{len(groups)}: {sc["id"]} ({sc["frames"]} frames)',flush=True)
                shot=ledger.check(sc);bg=background((w,h),sc,shot['setting_seed'])
                track=CameraTrack(sc,d,timeline);camera_report=track.audit(hz=30)
                camera_reports.append({'id':sc['id'],**camera_report})
                if camera_report['status']!='PASS':raise ValueError('Camera framing QA failed: '+sc['id'])
                edit=choose(previous_scene,{**sc,'rows':sc['speech_rows']});edits.append({'scene':sc['id'],**edit})
                for cid,p in sc['profiles'].items():identities.setdefault(cid,set()).add(p['identity_hash'])
                for j in range(sc['frames']):
                    t=(j+.5)/fps;center=sc['start_sample']+j*spf+spf//2;acc=None
                    for k in range(samples):
                        offset=((k+.5)/samples-.5)*.55/fps
                        im,states,hands,mode,err=render_frame(sc,cfg,d,clamp(t+offset,0,sc['duration']),center,bg,grain,timeline,track)
                        a=np.asarray(im,dtype=np.float32);acc=a if acc is None else acc+a
                    im=Image.fromarray(np.uint8(np.clip(acc/samples,0,255)))
                    im=blend(prev,im,t,edit,grain)
                    active=[r for r in sc['speech_rows'] if r['start_sample']<=center<r['end_sample']]
                    if len(active)>1:raise ValueError('Overlapping speech')
                    for cid,s in states.items():
                        if not any(r['character']==cid for r in active) and s['viseme']!='REST':raise ValueError('Unexpected listener mouth movement')
                        actions.add(s['action']);air=max(air,s['air_height'])
                    for r in active:
                        if role(r)=='character':seen[r['id']].add(bisect.bisect_right([q['end_sample'] for q in r['segments']],center-r['start_sample']))
                    modes.add(mode);maxerr=max(maxerr,err)
                    if sc.get('studio_prop'):
                        p=sc['studio_prop']
                        for key in ('pickup','release'):
                            if abs(t-p[key])<=.6/fps:contacts.append({'scene':sc['id'],'event':key,'frame':frames,'distance_world':round(math.dist(hands[p['owner']],p['point']),2)})
                    if j%max(1,fps//4)==0:
                        trace.append({'frame':frames,'scene':sc['id'],'camera':mode,'actors':{cid:{'action':s['action'],'viseme':s['viseme'],'root':list(s['root'])} for cid,s in states.items()}})
                    ff.stdin.write(im.tobytes());frames+=1
                prev=im.copy();previous_scene=sc
            ff.stdin.close();err=ff.stderr.read()
            if ff.wait():raise RuntimeError(err.decode(errors='replace'))
        except BaseException:ff.kill();ff.wait();raise
        for r in rows:
            long=[i for i,q in enumerate(r.get('segments',[])) if role(r)=='character' and q['phone']!='REST' and q['end_sample']-q['start_sample']>=spf]
            missing=[i for i in long if i not in seen[r['id']]]
            if role(r)=='character':cue_meta.append({'id':r['id'],'long_phones':len(long),'covered':len(long)-len(missing),'missing':missing,'review_required':r['review_required']})
            r={**r,'start_sample':r['start_sample']+total,'end_sample':r['end_sample']+total}
            allrows.append(r);speech_trace.append({k:r[k] for k in ('id','scene_id','character','text','start_sample','end_sample')}|{'role':role(r)})
            subs.extend([str(len(allrows)),stamp(r['start_sample']/RATE)+' --> '+stamp(r['end_sample']/RATE),('वाचक' if role(r)=='narrator' else cfg['characters'][r['character']]['name'])+': '+r['text'],''])
        chapter_meta.append({'chapter':idx+1,'scenes':[s['id'] for s in group],'samples':n,'frames':frames-start_frame,'start_sample':total})
        total+=n
    # Stream video chunks and PCM chunks into a single master; do not concatenate AAC priming.
    concat=work/'concat.txt';concat.write_text(''.join("file '"+str(v.resolve())+"'\n" for v in videos))
    silent=out/'silent.mp4';invoke(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',concat,'-c','copy',silent])
    with wave.open(str(out/'mix.wav'),'wb') as dst:
        dst.setnchannels(1);dst.setsampwidth(2);dst.setframerate(RATE)
        for idx in range(len(groups)):
            with wave.open(str(work/f'chapter-{idx:03d}'/'mix.wav'),'rb') as src:
                if (src.getnchannels(),src.getsampwidth(),src.getframerate())!=(1,2,RATE):raise ValueError('PCM format mismatch')
                while data:=src.readframes(65536):dst.writeframesraw(data)
    (out/'dialogue-hi.srt').write_text('\n'.join(subs),encoding='utf-8')
    master,final=mux_master(silent,out,allrows,total,fps);dest=out/'Living-Watercolor-Studio-V8.mp4';final.replace(dest)
    continuous=all(len(v)==1 for v in identities.values())
    status='PASS' if continuous and frames*spf==total and maxerr<1.1 and all(not q['missing'] for q in cue_meta) and master['loudness_pass'] and all(c['distance_world']<12 for c in contacts) else 'FAIL'
    report={'status':status,'duration_s':total/RATE,'frames':frames,'fps':fps,'resolution':[w,h],'chapters':chapter_meta,'actions_rendered':sorted(actions),'camera_modes':sorted(modes),'max_air_height_world':round(air,2),'max_leg_reach_error_world':round(maxerr,6),'prop_contacts':contacts,'identity_continuity':continuous,'speaker_isolation_pass':True,'phoneme_coverage':cue_meta,'master':master,'alignment_model':alignment['model'],'source_provenance':alignment.get('provenance'),'human_visual_voice_review_required':True}
    report.update(engine='V8',narration=raw.get('narrator',{'mode':'off'}),speech_QA=speech_reports,camera_QA=camera_reports,transition_edits=edits,sound_QA=sound_reports)
    dump(out/'speech-timeline.json',{'sample_rate':RATE,'cues':speech_trace});dump(out/'continuity-QA.json',ledger.report());dump(out/'studio-QA.json',report);dump(out/'motion-trace.json',trace)
    silent.unlink();(out/'mix.wav').unlink()
    import shutil;shutil.rmtree(work)
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    if status!='PASS':raise RuntimeError('Studio QA failed')
