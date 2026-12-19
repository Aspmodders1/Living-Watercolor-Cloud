"""Public bridge from the completed voice studio to a later animation/phoneme stage.
This consumes exact mastered PCM, never synthesizes speech or retimes phonemes."""
import hashlib,json,sys,wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'v2'))
from compile_story import compile_story

RATE=24000

def need(ok,msg):
    if not ok:raise ValueError(msg)

def load_pack(story_path,pack_dir,allow_review=False):
    story_path=Path(story_path);root=Path(pack_dir).resolve()
    story=compile_story(story_path)
    pack=json.loads((root/'voice-pack.json').read_text(encoding='utf-8'))
    need(pack.get('format')=='lwc-voice-pack-v1','Unknown voice pack format')
    need(pack.get('story_source_sha256')==hashlib.sha256(story_path.read_bytes()).hexdigest(),'Voice belongs to a different script revision')
    need(allow_review or pack.get('automated_screen')=='PASS','Recognition review not passed; explicit provisional flag required')
    clock=pack['clock'];need(clock['sample_rate']==RATE,'Unexpected clock rate')
    scenes=clock['scenes'];cues=clock['cues']
    need(len(scenes)==len(story['scenes']) and len(cues)==len(story['dialogue_timeline']),'Incomplete scene or cue coverage')
    scene_intervals={};pos=0
    for q,s in zip(scenes,story['scenes']):
        need(q['scene_id']==s['id'] and q['start_sample']==pos and type(q['duration_samples']) is int and q['duration_samples']>=s['duration']*RATE,'Invalid scene interval')
        scene_intervals[q['scene_id']]=(pos,pos+q['duration_samples']);pos+=q['duration_samples']
    need(pos==clock['duration_samples'],'Clock end mismatch')
    rows=[];end=0
    for idx,(q,c) in enumerate(zip(cues,story['dialogue_timeline']),1):
        need(q['id']==f'{idx:02d}' and all(q[k]==c[k] for k in ('scene_id','character','text')),'Mismatched cue identity/text')
        p=(root/q['file']).resolve();need(p.is_relative_to(root) and p.is_file(),'Invalid audio path')
        need(hashlib.sha256(p.read_bytes()).hexdigest()==q['sha256'],'Cue checksum mismatch')
        with wave.open(str(p),'rb') as f:
            n=f.getnframes();need((f.getnchannels(),f.getsampwidth(),f.getframerate())==(1,2,RATE),'Invalid PCM format')
        a=q['start_sample'];b=a+n;lo,hi=scene_intervals[q['scene_id']]
        need(type(a) is int and n==q['length_samples'] and n>0 and a>=max(end,lo) and b<=hi,'Audio overlap or truncation')
        need(q['local_start_sample']==a-lo,'Scene-local clock mismatch')
        rows.append({'id':q['id'],'speaker':q['character'],'text':q['text'],'scene_id':q['scene_id'],'start_sample':a,'end_sample':b,'duration_samples':n,'wav_path':str(p),'sample_rate':RATE})
        end=b
    return {'sample_rate':RATE,'duration_samples':pos,'cues':rows,'scenes':scenes,'source':pack['source'],'automated_screen':pack['automated_screen'],'human_listening_required':True}
