#!/usr/bin/env python3
"""V5 Studio: validated chapter schedule, active speaker, action IK, one final audio mux."""
import argparse,bisect,copy,json,math,sys,subprocess,wave
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab'),str(ROOT)]
from story import validate_story,compile_chapter,parse_script,cache_alignment
from action_motion import ActionDirector,prop_owned
from action_rig import paint,geometry
from visual import background,seat,lighting,particles
from cinema import camera
from story_render import field_noise,lantern,stamp,Brush
from pipeline import RATE,read_json,dump,schedule,mix_audio,transition,invoke
from render_cast import mux_master
from compile_cast import validate_alignment
from scene_bridge import SpeakerTimeline
from visemes import SHAPES,classify
from motion import clamp,ease
def render_frame(sc,cfg,d,t,center,bg,grain,timeline):
    im=bg.copy();states={};hands={};errors=[]
    for a in sc['cast']:
        cid=a['character'];_,v,m=timeline.sample(cid,center);states[cid]=d.sample(cid,t,center,m,v)
    seat(im,sc,d,t,cfg['seed'])
    owner=prop_owned(sc,t);prop=sc.get('studio_prop')
    if prop and not owner:
        x,y=prop['point'];z=states[prop['owner']]['root'][2]
        # Table under the parked lantern, at its exact support height.
        b=Brush(im,cfg['seed']);top=y+66*z
        b.shape([(x-32*z,top),(x+32*z,top),(x+32*z,top+7*z),(x-32*z,top+7*z)],(150,108,78),None)
        for side in (-1,1):b.stroke([(x+side*24*z,top+7*z),(x+side*26*z,states[prop['owner']]['root'][1])],(108,78,60),6,230)
        lantern(im,prop['point'],z,.55,t,cfg['seed'])
    elif prop:
        x,y=prop['point'];z=states[prop['owner']]['root'][2];b=Brush(im,cfg['seed']);top=y+66*z
        b.shape([(x-32*z,top),(x+32*z,top),(x+32*z,top+7*z),(x-32*z,top+7*z)],(150,108,78),None)
        for side in (-1,1):b.stroke([(x+side*24*z,top+7*z),(x+side*26*z,states[prop['owner']]['root'][1])],(108,78,60),6,230)
    for cid,s in sorted(states.items(),key=lambda it:it[1]['root'][1]):
        held=sc.get('prop',{}).get('owner')==cid
        hand,z,wrists,g=paint(im,sc['profiles'][cid],s,holding=held);hands[cid]=hand
        if owner==cid or held:lantern(im,hand,z,.60,t,cfg['seed'])
        for leg in g['legs'].values():errors.append(leg['reach_error'])
    particles(im,sc,t,cfg['seed'])
    lighting(im,sc,t)
    a=np.asarray(im,dtype=np.float32);light=a.mean(axis=2);a+=grain[:,:,None]*(.73+(255-light)/115)[:,:,None]
    im,mode=camera(Image.fromarray(np.uint8(np.clip(a,0,255))),sc,d,t,states)
    return im,states,hands,mode,max(errors,default=0)
def render(raw,catalog_path,alignment,out,width=None,samples=1):
    groups=validate_story(raw);fps=raw['fps'];spf=RATE//fps;w=width or raw['width'];h=round(w*16/9/2)*2
    grain=field_noise(w,h,raw['seed']);out.mkdir(parents=True,exist_ok=True);work=out/'work';work.mkdir(exist_ok=True)
    allrows=[];chapter_meta=[];trace=[];videos=[];total=0;frames=0;subs=[];identities={};phone_seen={};cue_meta=[];prev=None;actions=set();modes=set();maxerr=0.;contacts=[];air=0.;still=0
    # Prevalidate global cue identity; every supplied recording must be consumed exactly once.
    wanted=[(q['id'],s['id'],q['character'],q['text']) for s in raw['scenes'] for q in sorted(s['dialogue'],key=lambda q:q['at'])]
    actual=[(c['id'],c['scene_id'],c['character'],c['text']) for c in alignment['cues']]
    if wanted!=actual:raise ValueError('Alignment does not match story exactly')
    for idx,group in enumerate(groups):
        ch=work/f'chapter-{idx:03d}';ch.mkdir(exist_ok=True);cfg,b=compile_chapter(raw,group,catalog_path)
        selected={s['id'] for s in group};al={**alignment,'cues':[c for c in alignment['cues'] if c['scene_id'] in selected]}
        validate_alignment(cfg,al);rows,n=schedule(cfg,al,b)
        if total+n>1800*RATE:raise ValueError('Expanded audio exceeds 30 minute cap')
        timeline=SpeakerTimeline(rows);ds=[ActionDirector(sc,sc['rows'],cfg['characters'],cfg['seed']+idx*17+i) for i,sc in enumerate(cfg['scenes'])]
        mix_audio(cfg,rows,n,ds,ch)
        video=ch/'silent.mp4';videos.append(video)
        ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{w}x{h}','-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',str(video)],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
        seen={r['id']:set() for r in rows};start_frame=frames
        try:
            for sc,d in zip(cfg['scenes'],ds):
                print(f'Chapter {idx+1}/{len(groups)}: {sc["id"]} ({sc["frames"]} frames)',flush=True)
                bg=background((w,h),sc,cfg['seed']+len(chapter_meta)*79+len(trace)//fps)
                for cid,p in sc['profiles'].items():identities.setdefault(cid,set()).add(p['identity_hash'])
                for j in range(sc['frames']):
                    t=(j+.5)/fps;center=sc['start_sample']+j*spf+spf//2;acc=None
                    for k in range(samples):
                        offset=((k+.5)/samples-.5)*.55/fps
                        im,states,hands,mode,err=render_frame(sc,cfg,d,clamp(t+offset,0,sc['duration']),center,bg,grain,timeline)
                        a=np.asarray(im,dtype=np.float32);acc=a if acc is None else acc+a
                    im=Image.fromarray(np.uint8(np.clip(acc/samples,0,255)))
                    if prev is not None and t<.25:im=transition(prev,im,t/.25,'water-bleed',grain)
                    active=[r for r in sc['rows'] if r['start_sample']<=center<r['end_sample']]
                    if len(active)>1:raise ValueError('Overlapping speech')
                    for cid,s in states.items():
                        if not any(r['character']==cid for r in active) and s['viseme']!='REST':raise ValueError('Unexpected listener mouth movement')
                        actions.add(s['action']);air=max(air,s['air_height'])
                    for r in active:seen[r['id']].add(bisect.bisect_right([q['end_sample'] for q in r['segments']],center-r['start_sample']))
                    modes.add(mode);maxerr=max(maxerr,err)
                    if sc.get('studio_prop'):
                        p=sc['studio_prop']
                        for key in ('pickup','release'):
                            if abs(t-p[key])<=.6/fps:contacts.append({'scene':sc['id'],'event':key,'frame':frames,'distance_world':round(math.dist(hands[p['owner']],p['point']),2)})
                    if j%max(1,fps//4)==0:
                        trace.append({'frame':frames,'scene':sc['id'],'camera':mode,'actors':{cid:{'action':s['action'],'viseme':s['viseme'],'root':list(s['root'])} for cid,s in states.items()}})
                    ff.stdin.write(im.tobytes());frames+=1
                prev=im.copy()
            ff.stdin.close();err=ff.stderr.read()
            if ff.wait():raise RuntimeError(err.decode(errors='replace'))
        except BaseException:ff.kill();ff.wait();raise
        for r in rows:
            long=[i for i,q in enumerate(r['segments']) if q['phone']!='REST' and q['end_sample']-q['start_sample']>=spf]
            missing=[i for i in long if i not in seen[r['id']]]
            cue_meta.append({'id':r['id'],'long_phones':len(long),'covered':len(long)-len(missing),'missing':missing,'review_required':r['review_required']})
            r={**r,'start_sample':r['start_sample']+total,'end_sample':r['end_sample']+total}
            allrows.append(r)
            subs.extend([str(len(allrows)),stamp(r['start_sample']/RATE)+' --> '+stamp(r['end_sample']/RATE),cfg['characters'][r['character']]['name']+': '+r['text'],''])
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
    master,final=mux_master(silent,out,allrows,total,fps);dest=out/'Living-Watercolor-Studio-V5.mp4';final.replace(dest)
    continuous=all(len(v)==1 for v in identities.values())
    status='PASS' if continuous and frames*spf==total and maxerr<1.1 and all(not q['missing'] for q in cue_meta) and master['loudness_pass'] and all(c['distance_world']<12 for c in contacts) else 'FAIL'
    report={'status':status,'duration_s':total/RATE,'frames':frames,'fps':fps,'resolution':[w,h],'chapters':chapter_meta,'actions_rendered':sorted(actions),'camera_modes':sorted(modes),'max_air_height_world':round(air,2),'max_leg_reach_error_world':round(maxerr,6),'prop_contacts':contacts,'identity_continuity':continuous,'speaker_isolation_pass':True,'phoneme_coverage':cue_meta,'master':master,'alignment_model':alignment['model'],'source_provenance':alignment.get('provenance'),'human_visual_voice_review_required':True}
    dump(out/'studio-QA.json',report);dump(out/'motion-trace.json',trace)
    silent.unlink();(out/'mix.wav').unlink()
    import shutil;shutil.rmtree(work)
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    if status!='PASS':raise RuntimeError('Studio QA failed')
def main():
    p=argparse.ArgumentParser();p.add_argument('--story',type=Path,default=ROOT/'studio/demo-story.json');p.add_argument('--catalog',type=Path,default=ROOT/'character-engine/demo-catalog.json');p.add_argument('--alignment',type=Path,default=ROOT/'character-engine/demo-alignment.json');p.add_argument('--out',type=Path,required=True);p.add_argument('--width',type=int,choices=(360,540,720));p.add_argument('--samples',type=int,choices=(1,2),default=1);p.add_argument('--script',type=Path);p.add_argument('--prepare-only',action='store_true');p.add_argument('--neural',action='store_true');a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    raw=read_json(a.story);al=read_json(a.alignment);catalog=a.catalog
    if a.script:
        raw,cat=parse_script(a.script.read_text(encoding='utf-8'),width=a.width or 540);catalog=a.out/'catalog.json';dump(catalog,cat);dump(a.out/'story.json',raw)
        if a.prepare_only:return
        if a.neural:
            from speech import generate_alignment
            al=generate_alignment(raw,a.out/'voices',al)
        else:al=cache_alignment(raw,al)
        dump(a.out/'alignment.json',al)
    render(raw,catalog,al,a.out,a.width,a.samples)
if __name__=='__main__':main()
