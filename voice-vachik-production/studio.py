#!/usr/bin/env python3
"""Native Hindi clarity reference for the same 11-shot dialogue script.
Vachik has fixed speaker style; no claim that emotion tags are supported."""
import argparse,json,sys,hashlib,os,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
for p in ('voice-lab','voice-production','voice-qc','v2'):sys.path.insert(0,str(ROOT/p))
from quality import wav_save,wav_read,master,invoke
from timing import schedule,RATE
from review import assess
from compile_story import compile_story

MODEL='viswamaicoe/vachik-bhava-indic-82M-full'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--story',type=Path,default=ROOT/'v2/story.json');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    import torch,vachik
    from faster_whisper import WhisperModel
    from huggingface_hub import HfApi
    torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1)
    revision=HfApi().model_info(MODEL).sha
    tts=vachik.from_pretrained(MODEL)
    asr=WhisperModel('large-v3-turbo',device='cpu',compute_type='int8',cpu_threads=4,num_workers=1)
    story=compile_story(a.story);direct=json.loads((ROOT/'voice-production/direct.json').read_text())
    out=a.output;out.mkdir(parents=True,exist_ok=True);(out/'takes').mkdir(exist_ok=True);(out/'cues').mkdir(exist_ok=True)
    records=[];waves=[]
    for idx,(cue,note) in enumerate(zip(story['dialogue_timeline'],direct['cues']),1):
        cid=f'{idx:02d}';start=time.monotonic();voice=direct[cue['character']]['vachik']
        raw=out/'takes'/f'{cid}-raw.wav';dest=out/'cues'/f'{cid}.wav'
        wav_save(raw,np.asarray(tts(cue['text'],voice=voice)),int(tts.sample_rate))
        m=master(raw,dest);x,sr=wav_read(dest)
        if sr!=RATE:raise ValueError('Mismatched sample rate')
        segments,_=asr.transcribe(str(dest),language='hi',task='transcribe',beam_size=5,condition_on_previous_text=False,temperature=0)
        r=assess(cue['text'],' '.join(s.text.strip() for s in segments))
        screened=m['technical_pass'] and r['cer'] is not None and r['cer']<=.12 and r['wer']<=.40
        row={'attempt':1,**m,'recognition':r,'seconds_to_generate_and_check':round(time.monotonic()-start,2)}
        q={'id':cid,'scene_id':cue['scene_id'],'character':cue['character'],'text':cue['text'],'speaker':voice,'style':'fixed-speaker-style','requested_style':note['style'],'director_note':note['direction'],'selected_take':row,'all_takes':[row],'automated_screen_pass':screened,'file':str(dest.relative_to(out)),'sha256':sha(dest)}
        records.append(q);waves.append(x);print(json.dumps(q,ensure_ascii=False),flush=True)
    clock=schedule(story,[len(x) for x in waves]);mix=np.zeros(clock['duration_samples'],dtype=np.float32)
    for q,x,r in zip(clock['cues'],waves,records):
        begin=q['start_sample'];mix[begin:begin+len(x)]=x
        q.update(file=r['file'],sha256=r['sha256'],style=r['style'],automated_screen_pass=r['automated_screen_pass'])
    wav_save(out/'dialogue-only.wav',mix,RATE)
    invoke(['ffmpeg','-y','-loglevel','error','-i',out/'dialogue-only.wav','-c:a','libmp3lame','-b:a','128k',out/'dialogue-studio.mp3'])
    audition=np.concatenate([v for x in waves for v in (x,np.zeros(round(.40*RATE),dtype=np.float32))])
    wav_save(out/'dialogue-audition.wav',audition,RATE)
    invoke(['ffmpeg','-y','-loglevel','error','-i',out/'dialogue-audition.wav','-c:a','libmp3lame','-b:a','128k',out/'dialogue-audition.mp3'])
    report={'format':'lwc-voice-pack-v1','source':'Vachik Bhava Hindi','model':MODEL,'model_revision_observed':revision,'story_title':story['title'],'story_source_sha256':sha(a.story),'clock':clock,'takes':records,'automated_screen':'PASS' if all(r['automated_screen_pass'] for r in records) else 'REVIEW_REQUIRED','human_listening_required':True,'emotion_quality_certified':False,'notes':'Native Hindi gender voice selectors; fixed model speaker style, no direct emotion tags. Reference for intelligibility.'}
    (out/'voice-pack.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Voice pack',report['automated_screen'],'duration',clock['duration_samples']/RATE,flush=True)
if __name__=='__main__':main()
