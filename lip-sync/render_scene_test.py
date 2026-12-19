#!/usr/bin/env python3
"""Real two-actor V2 scene using the new lip-sync bridge, original voices intact."""
import argparse,json,math,hashlib,sys,subprocess
from pathlib import Path
import numpy as np
from scipy.signal import correlate
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'v2'));sys.path.insert(0,str(ROOT/'voice-lab'))
from story_render import paint_background,field_noise
from scene_bridge import SpeakerTimeline,draw_story_frame
from quality import wav_read,wav_save,invoke
RATE=24000
def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();out=a.out
 story=json.loads((ROOT/'v2/story.json').read_text());align=json.loads((out/'phonemes.json').read_text())
 scene=next(s.copy() for s in story['scenes'] if s['id']=='the-stranger')
 assert len(scene['dialogue'])==2
 prepared={c['character']:c for c in align['cues'] if c['scene_id']==scene['id']}
 rows=[];waves=[];end=0
 for script in sorted(scene['dialogue'],key=lambda d:d['at']):
    c=prepared[script['character']]
    assert c['text']==script['text']
    source=ROOT/c['file'];assert hashlib.sha256(source.read_bytes()).hexdigest()==c['source_sha256']
    x,sr=wav_read(source);assert sr==RATE and len(x)==c['samples']
    start=max(round(script['at']*RATE),end+round(.12*RATE) if rows else 0);end=start+len(x)
    rows.append({'id':c['id'],'character':c['character'],'start_sample':start,'end_sample':end,'segments':c['segments']});waves.append((start,x))
 fps=24;spf=RATE//fps;scene['duration']=max(scene['duration'],math.ceil((end+RATE*.2)/RATE))
 frames=scene['duration']*fps;timeline=SpeakerTimeline(rows);mix=np.zeros(frames*spf,dtype=np.float32)
 for start,x in waves:mix[start:start+len(x)]=x
 bg=paint_background((540,960),scene,208);grain=field_noise(540,960,108)
 v=out/'scene-silent.mp4';p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-video_size','540x960','-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',str(v)],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
 isolated=0;trace=[]
 try:
    for i in range(frames):
        center=i*spf+spf//2
        active=[r['character'] for r in rows if r['start_sample']<=center<r['end_sample']]
        state={k:timeline.sample(k,center)[1] for k in story['characters']}
        assert all(val=='REST' for k,val in state.items() if k not in active)
        isolated+=1;trace.append({'frame':i,'sample':center,'speakers':active,'visemes':state})
        im=draw_story_frame(scene,story['characters'],i/fps,center,bg,grain,timeline,108)
        p.stdin.write(im.tobytes())
    p.stdin.close();err=p.stderr.read()
    if p.wait():raise RuntimeError(err.decode(errors='replace'))
 except BaseException:p.kill();p.wait();raise
 audio=out/'scene-dialogue.wav';wav_save(audio,mix,RATE)
 final=out/'phoneme-lipsync-scene.mp4'
 invoke(['ffmpeg','-y','-loglevel','error','-i',v,'-i',audio,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',final])
 decoded=out/'scene-decoded.wav';invoke(['ffmpeg','-y','-loglevel','error','-i',final,'-vn','-ar',str(RATE),'-ac','1','-c:a','pcm_s16le',decoded]);y,_=wav_read(decoded)
 lags=[]
 for start,x in waves:
    a0=max(0,start-2400);b0=min(len(y),start+len(x)+2400);yy=y[a0:b0];corr=correlate(yy,x,mode='valid',method='fft');best=int(np.argmax(corr));z=yy[best:best+len(x)]
    lags.append({'lag_samples':a0+best-start,'correlation':round(float(np.dot(x,z)/max(1e-9,np.linalg.norm(x)*np.linalg.norm(z))),5)})
 qa={'frames':frames,'fps':fps,'duration_s':scene['duration'],'speaker_isolation_frames':isolated,'speech_clock_checks':lags,'pass':isolated==frames and all(abs(x['lag_samples'])<=spf and x['correlation']>=.95 for x in lags),'body_motion_changed':False}
 (out/'scene-sync-QA.json').write_text(json.dumps(qa,indent=2)+'\n')
 (out/'scene-frame-trace.json').write_text(json.dumps(trace,indent=2)+'\n')
 decoded.unlink();v.unlink();audio.unlink()
 print('SCENE QA',json.dumps(qa),flush=True)
 if not qa['pass']:raise RuntimeError('Two-character scene speech synchronization failed')
if __name__=='__main__':main()
