#!/usr/bin/env python3
"""Render a validated JSON shot plan with the V12 painted-motion library.
Each authored clip can be reordered/trimmed/retimed. External aligned Hindi
speech preserves source sample clock; no network or TTS needed at render time.
"""
from render_v12 import *
from dataclasses import dataclass
CLIPS={n:(a,b) for n,a,b in SHOT_LIST}
@dataclass(frozen=True)
class Shot:
    scene:str
    source:float
    source_duration:float
    frames:int
    offset:int
    speech:object=None
def load_plan(path):
    path=Path(path).resolve();raw=json.loads(path.read_text())
    if raw.get('version')!=1:raise ValueError('version 1 required')
    if not isinstance(raw.get('shots'),list) or not 1<=len(raw['shots'])<=60:raise ValueError('1–60 shots required')
    result=[];offset=0
    for s in raw['shots']:
        n=s['scene']
        if n not in CLIPS:raise ValueError(f'Unknown scene: {n}')
        a,b=CLIPS[n];sp=None
        if n=='speech':
            if bool(s.get('wav'))!=bool(s.get('alignment')):raise ValueError('Speech needs WAV and alignment together')
            sp=Speech(path.parent/s['wav'],path.parent/s['alignment']) if s.get('wav') else Speech()
            # Full utterance, exact audio clock, .05 sec lead and .30 sec tail.
            frames=math.ceil((sp.total/SR+.35)*FPS)
            if any(k in s for k in ('start','end','duration')):raise ValueError('Speech may not be time-stretched')
            source=a;source_duration=frames/FPS
        else:
            start=float(s.get('start',0));end=float(s.get('end',b-a))
            if not (0<=start<end<=b-a+1e-8):raise ValueError(f'{n}: invalid source interval')
            source=a+start;source_duration=end-start
            duration=float(s.get('duration',source_duration))
            if not .67*source_duration<=duration<=2*source_duration:raise ValueError('Retiming outside approved range')
            frames=max(1,round(duration*FPS))
        result.append(Shot(n,source,source_duration,frames,offset,sp));offset+=frames
    if offset>FPS*180:raise ValueError('Maximum plan duration three minutes')
    return result
def render_plan(plan,out):
    out=Path(out);out.mkdir(exist_ok=True,parents=True)
    total=sum(s.frames for s in plan);engine=Engine();trace=[]
    t=np.arange(round(total/FPS*SR))/SR
    mix=(np.sin(2*np.pi*130.81*t)+.30*np.sin(2*np.pi*196*t))*.018
    mix*=np.minimum(1,t/.2)*np.minimum(1,(total/FPS-t)/.2)
    for s in plan:
        if s.speech:
            start=round(s.offset/FPS*SR+.05*SR);end=start+s.speech.total
            mix[start:end]=mix[start:end]*.25+s.speech.pcm*.9
    wav=out/'plan-audio.wav'
    with wave.open(str(wav),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR);f.writeframes((np.clip(mix,-.98,.98)*32767).astype('<i2').tobytes())
    target=out/'Painted-V12-Custom-Plan.mp4'
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(wav),'-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(target)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as ff:
        for s in plan:
            if s.speech:engine.speech=s.speech
            for j in range(s.frames):
                source=s.source+j/FPS if s.speech else s.source+(j/s.frames)*s.source_duration
                im,st=engine.frame(source);st.update(frame=s.offset+j,plan_scene=s.scene,source_time=source)
                trace.append(st);ff.stdin.write(im.tobytes())
        ff.stdin.close()
        if ff.wait():raise RuntimeError('ffmpeg failed')
    (out/'plan-trace.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2))
    return target
def validate_plan(plan,target):
    total=sum(s.frames for s in plan)
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(target)]))
    video=next(st for st in info['streams'] if st['codec_type']=='video')
    assert int(video['nb_frames'])==total
    decoded=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(target),'-map','0:a:0','-f','s16le','-ac','1','-ar',str(SR),'-']),'<i2').astype(np.float32)
    trace=json.loads((Path(target).parent/'plan-trace.json').read_text())
    assert len(trace)==total
    for s in plan:
        if s.speech:
            a=round(s.offset/FPS*SR+.05*SR);b=a+s.speech.total
            corr=float(np.corrcoef(decoded[a:b],s.speech.pcm)[0,1]);assert corr>.95,corr
            for x in trace[s.offset:s.offset+s.frames]:
                expected=s.speech.sample(x['source_time']+.5/FPS)
                assert x['phone']==expected['phone'] and x['art']==expected['art']
    subprocess.run(['ffmpeg','-v','error','-i',str(target),'-f','null','-'],check=True)
    return {'status':'PASS','frames':total,'shots':[s.scene for s in plan]}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('plan',type=Path);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    shots=load_plan(a.plan);target=render_plan(shots,a.out)
    print(json.dumps(validate_plan(shots,target)));print(target)
if __name__=='__main__':main()
