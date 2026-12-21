"""Reusable V13 shot-plan renderer. Uses the same corrected motion library."""
from render_v13 import *
from dataclasses import dataclass
CLIPS={n:(a,b) for n,a,b in SHOTS}
@dataclass(frozen=True)
class Shot:
    scene:str
    source:float
    source_duration:float
    frames:int
    offset:int
    speech:object=None
def load_plan(path):
    path=Path(path).resolve();raw=json.loads(path.read_text());assert raw.get('version')==1
    if not 1<=len(raw['shots'])<=60:raise ValueError('1-60 shots required')
    plan=[];offset=0
    for item in raw['shots']:
        n=item['scene'];a,b=CLIPS[n];speech=None
        if n=='speech':
            if bool(item.get('wav'))!=bool(item.get('alignment')):raise ValueError('WAV + alignment required together')
            src=v12.Speech(path.parent/item['wav'],path.parent/item['alignment']) if item.get('wav') else v12.Speech()
            speech=ExpressiveSpeech(src)
            if any(k in item for k in ['start','end','duration']):raise ValueError('Speech cannot be retimed')
            frames=math.ceil((.15+speech.total/SR+.30)*FPS);source=a;dur=frames/FPS
        else:
            start=float(item.get('start',0));end=float(item.get('end',b-a))
            if not 0<=start<end<=b-a+1e-8:raise ValueError('Invalid source interval')
            source=a+start;dur=end-start;length=float(item.get('duration',dur))
            if not .75*dur<=length<=1.65*dur:raise ValueError('Retiming exceeds motion-safe bounds')
            frames=max(1,round(length*FPS))
        plan.append(Shot(n,source,dur,frames,offset,speech));offset+=frames
    if offset>180*FPS:raise ValueError('Plan max 3 minutes')
    return plan
def render(plan,out):
    out=Path(out);out.mkdir(exist_ok=True,parents=True);frames=sum(s.frames for s in plan)
    t=np.arange(round(frames/FPS*SR))/SR
    bed=(np.sin(2*np.pi*130.81*t)+.3*np.sin(2*np.pi*196*t))*.014
    env=np.minimum(1,t/.2)*np.minimum(1,(frames/FPS-t)/.2)
    for s in plan:
        if s.speech:
            # Fade the bed outside each speech shot; it is exactly zero
            # during speech and does not add discontinuities at boundaries.
            a=s.offset/FPS;b=(s.offset+s.frames)/FPS
            fade=np.ones(len(t));inside=(t>=a)&(t<b);fade[inside]=0
            lead=(t>=a-.16)&(t<a);fade[lead]=np.clip((a-t[lead])/.16,0,1)
            tail=(t>=b)&(t<b+.16);fade[tail]=np.clip((t[tail]-b)/.16,0,1)
            env*=fade
    mix=bed*env
    for s in plan:
        if s.speech:
            a=round((s.offset/FPS+.15)*SR);mix[a:a+s.speech.total]+=s.speech.pcm
    wav=out/'plan-audio.wav'
    with wave.open(str(wav),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR);f.writeframes((np.clip(mix,-.98,.98)*32767).astype('<i2').tobytes())
    video=out/'Painted-V13-Custom-Plan.mp4';engine=Engine();trace=[]
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(wav),'-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',str(video)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as ff:
        for s in plan:
            if s.speech:engine.speech=s.speech
            for j in range(s.frames):
                source=s.source+j/FPS if s.speech else s.source+j/s.frames*s.source_duration
                im,st=engine.frame(source);st.update(frame=s.offset+j,source_time=source,plan_scene=s.scene)
                trace.append(st);ff.stdin.write(im.tobytes())
        ff.stdin.close()
        if ff.wait():raise RuntimeError('encoding failed')
    (out/'plan-trace.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2))
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(video)]))
    assert int(next(st for st in info['streams'] if st['codec_type']=='video')['nb_frames'])==frames
    decoded=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(video),'-map','0:a:0','-f','s16le','-ac','1','-ar',str(SR),'-']),'<i2').astype(np.float32)
    for s in plan:
        if s.speech:
            a=round((s.offset/FPS+.15)*SR)
            assert float(np.corrcoef(decoded[a:a+s.speech.total],s.speech.pcm)[0,1])>.98
            for x in trace[s.offset:s.offset+s.frames]:
                expected=s.speech.sample(x['source_time']+.5/FPS)
                assert x['phone']==expected['phone'] and x['art']==expected['art']
    subprocess.run(['ffmpeg','-v','error','-i',str(video),'-f','null','-'],check=True)
    print(json.dumps({'status':'PASS','frames':frames,'shots':[s.scene for s in plan]}));return video
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('plan',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();print(render(load_plan(a.plan),a.out))
