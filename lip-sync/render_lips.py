#!/usr/bin/env python3
"""Render exact sample-clock synchronized original watercolor close-ups."""
import argparse,hashlib,json,math,subprocess,sys,wave
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.signal import correlate
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'v2'))
sys.path.insert(0,str(ROOT/'voice-lab'))
from story_render import paint_background, field_noise, particles, W,H
from character import paint_actor
from visemes import Track,SHAPES,classify
from quality import wav_read,wav_save,invoke
RATE=24000
def render_frame(bg,grain,actor,character,sec,dur,pose,seed,scene):
    im=bg.copy()
    paint_actor(im,actor,character,sec,dur,pose,seed,False)
    a=np.asarray(im,dtype=np.float32);light=a.mean(axis=2)
    a+=grain[:,:,None]*(.73+(255-light)/115)[:,:,None]
    return Image.fromarray(np.uint8(np.clip(a,0,255)))
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);ap.add_argument('--demo',type=Path,default=ROOT/'lip-sync/demo.json');ap.add_argument('--story',type=Path,default=ROOT/'v2/story.json');a=ap.parse_args()
    cfg=json.loads(a.demo.read_text());story=json.loads(a.story.read_text());q=json.loads((a.out/'phonemes.json').read_text())
    fps=cfg['fps'];assert RATE%fps==0;spf=RATE//fps;w=cfg['width'];h=round(w*16/9/2)*2
    case={c['id']:c for c in q['cues']};scenes={s['id']:s for s in story['scenes']}
    # Every sample is placed on a shared timeline, with no audio stretching.
    npre=round(.30*fps);ntail=round(.40*fps);frame=0;audio=[];trace=[];plans=[];shots={};contact={}
    grain=field_noise(w,h,108)
    p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{w}x{h}','-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',str(a.out/'video-silent.mp4')],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        for c in cfg['cues']:
            cid=c['id'];z=case[cid];path=ROOT/c['file'];assert hashlib.sha256(path.read_bytes()).hexdigest()==z['source_sha256']
            x,sr=wav_read(path);assert sr==RATE and len(x)==z['samples']
            speech_frames=math.ceil(len(x)/spf);n=npre+speech_frames+ntail
            track=Track(z['segments'],len(x));sc=scenes[c['scene_id']]
            orig=next(v for v in sc['cast'] if v['character']==c['character'])
            # Same original character proportions and artwork, close-up so mouth shapes remain visible.
            actor={**orig,'motion':'idle','from':[360,1790,4.2],'to':[360,1790,4.2],'arrive':1,'facing':1}
            bg=paint_background((w,h),sc,108+int(cid)*79)
            start_frame=frame;start_sample=frame*spf+npre*spf
            audio.append(np.pad(x,(npre*spf,n*spf-npre*spf-len(x))))
            frame_idx_by_phone=set()
            print('Rendering',cid,n,'frames',flush=True)
            for j in range(n):
                rel=(j-npre)*spf+spf//2
                phone,name,morph=track.sample(rel)
                frame_image=render_frame(bg,grain,actor,story['characters'][c['character']],j/fps,n/fps,morph,108+int(cid)*9,sc)
                p.stdin.write(frame_image.tobytes())
                trace.append({'frame':frame,'cue':cid,'audio_sample_center':frame*spf+spf//2,'cue_sample_center':int(rel),'phone':phone,'viseme':name,'morph':[round(x,4) for x in morph]})
                if phone!='REST':
                    i=np.searchsorted(track.ends,rel,side='right')
                    if i<len(track.seg):frame_idx_by_phone.add(int(i))
                if name not in contact and phone!='REST':
                    # Crop around mouth, original close-up, for visual shape inspection.
                    contact[name]=(frame_image.crop((w//2-78,round(h*.443),w//2+78,round(h*.49)+42)),phone)
                frame+=1
            phone_intervals=[(i,v) for i,v in enumerate(track.seg) if v['phone']!='REST']
            expected=[i for i,v in phone_intervals if v['end_sample']-v['start_sample']>=spf]
            missing=[i for i in expected if i not in frame_idx_by_phone]
            plans.append({'id':cid,'speaker':c['character'],'first_frame':start_frame,'last_frame_exclusive':frame,'audio_start_sample':start_sample,'audio_end_sample':start_sample+len(x),'audio_source_sha256':z['source_sha256'],'phone_count':len(phone_intervals),'phones_at_least_one_frame':len(expected),'missing_long_phones':missing,'seen_phone_intervals':len(frame_idx_by_phone)})
        p.stdin.close();err=p.stderr.read();code=p.wait()
        if code:raise RuntimeError(err.decode(errors='replace'))
    except BaseException:
        p.kill();p.wait();raise
    mix=np.concatenate(audio);assert len(mix)==frame*spf
    wav_save(a.out/'dialogue.wav',mix,RATE)
    final=a.out/'phoneme-lipsync-demo.mp4'
    invoke(['ffmpeg','-y','-loglevel','error','-i',a.out/'video-silent.mp4','-i',a.out/'dialogue.wav','-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',final])
    # Correlation of decoded AAC with source speech verifies actual mux delay, not phonetic accuracy.
    decoded=a.out/'decoded.wav'
    invoke(['ffmpeg','-y','-loglevel','error','-i',final,'-map','0:a:0','-ar',str(RATE),'-ac','1','-c:a','pcm_s16le',decoded])
    y,_=wav_read(decoded);lag_bound=RATE//8
    correlations=[]
    for plan in plans:
        lo=plan['audio_start_sample'];hi=plan['audio_end_sample'];u=mix[lo:hi]
        a0=max(0,lo-lag_bound);b0=min(len(y),hi+lag_bound)
        yy=y[a0:b0]
        if len(yy)<len(u):raise ValueError('Decoded audio shorter than cue')
        scores=correlate(yy,u,mode='valid',method='fft')
        best=int(np.argmax(scores));lag=a0+best-lo;v=yy[best:best+len(u)]
        corr=float(np.dot(u,v)/max(1e-9,float(np.linalg.norm(u)*np.linalg.norm(v))))
        correlations.append({'id':plan['id'],'lag_samples':lag,'lag_ms':round(lag/RATE*1000,3),'correlation':round(corr,5)})
    (a.out/'frames.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2)+'\n')
    # A diagnostic contact sheet uses captured pixels rather than a synthetic diagram.
    cols=4;rows=math.ceil(len(contact)/cols);sheet=Image.new('RGB',(cols*168,max(1,rows)*118),(239,228,211));d=ImageDraw.Draw(sheet)
    for i,(name,(im,phone)) in enumerate(contact.items()):
        xx=(i%cols)*168;yy=(i//cols)*118
        sheet.paste(im.resize((150,89)),(xx+9,yy+3));d.text((xx+9,yy+94),name,fill=(67,45,45))
    sheet.save(a.out/'viseme-contact.png')
    qa={'rendered_frames':frame,'fps':fps,'resolution':[w,h],'duration_s':frame/fps,'samples':len(mix),'sample_rate':RATE,'plans':plans,'mux_audio_checks':correlations,'visible_viseme_classes':sorted(contact),'unmapped_phonemes':sorted({r['phone'] for r in trace if r['viseme']=='GENERIC'}),'audio_clock_pass':all(abs(q['lag_samples'])<=spf and q['correlation']>=.95 for q in correlations),'long_phone_frame_coverage_pass':all(not r['missing_long_phones'] for r in plans),'human_alignment_review_required':True}
    (a.out/'lip-sync-QA.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2)+'\n')
    (a.out/'video-silent.mp4').unlink();decoded.unlink()
    print('QA',json.dumps(qa,ensure_ascii=False),flush=True)
    if not qa['audio_clock_pass'] or not qa['long_phone_frame_coverage_pass']:raise RuntimeError('Sync/coverage check failed')
if __name__=='__main__':main()
