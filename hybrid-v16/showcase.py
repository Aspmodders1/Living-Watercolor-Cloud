"""Five scene pairs + the verified Hindi recording (no new TTS/API calls)."""
from pathlib import Path
import argparse,subprocess,json,wave
import numpy as np
from cast_v16 import PaintedCast,CAT,SHAPES,ROOT,REPO,W,H
from story_cast import Track
def run(out):
    out.mkdir(parents=True,exist_ok=True)
    e=PaintedCast();ids=list(e.faces);fps=30
    cue=json.loads((REPO/'hybrid-v12/assets/qa-dialogue-alignment.json').read_text())['cue']
    wav=REPO/'hybrid-v12/assets/qa-dialogue.wav'
    import hashlib
    assert hashlib.sha256(wav.read_bytes()).hexdigest()==cue['source_sha256']
    with wave.open(str(wav),'rb') as f:
        assert (f.getnchannels(),f.getsampwidth(),f.getframerate())==(1,2,24000)
        pcm=f.readframes(f.getnframes())
    tr=Track(cue['segments'],cue['samples']);assert len(pcm)==cue['samples']*2
    pairframes=36;prefix=pairframes*5;pause=6;speechframes=(cue['samples']+799)//800;total=prefix+pause+speechframes+10
    s=out/'demo.wav'
    with wave.open(str(s),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(b'\x00'*((prefix+pause)*1600)+pcm+b'\x00'*((total-prefix-pause)*1600-len(pcm)))
    video=out/'Living-Watercolor-V16-Corrected-Demo.mp4'
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-i',str(s),'-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',str(video)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as ff:
        for i,place in enumerate(('home','school','village','courtyard','clinic')):
            pair=ids[i*2:i*2+2]
            plan={'cast':[{'id':k,'design':k} for k in pair]};sc={'location':place,'cast':pair,'shot':'wide'}
            for j in range(pairframes):
                im=e.frame(sc,plan,j/fps);assert im.mode=='RGB';ff.stdin.write(im.tobytes())
            print('Checked cast pair',i+1,flush=True)
        plan={'cast':[{'id':'meera','design':'young_woman'}]};q={'speaker':'meera','emotion':'worried','text':'कौन है? इतनी रात को?'}
        sc={'location':'home','time':'evening','cast':['meera'],'shot':'medium','speech':[q]}
        for j in range(total-prefix):
            n=(j-pause)*800+400;active=0<=n<cue['samples'];shape=tr.sample(n)[2] if active else SHAPES['REST']
            im=e.frame(sc,plan,j/30,q if active else None,shape);assert im.mode=='RGB';ff.stdin.write(im.tobytes())
        ff.stdin.close();assert ff.wait()==0
    subprocess.run(['ffmpeg','-v','error','-i',str(video),'-f','null','-'],check=True)
    (out/'demo-qa.json').write_text(json.dumps({'frames':total,'fps':fps,'speech_samples':cue['samples'],'silent_showcase_frames':prefix,'designs':ids,'audio':'existing matching Hindi QA recording'},indent=2))
    print(video,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.out)
