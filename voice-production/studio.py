#!/usr/bin/env python3
"""Dialogue-first production: bounded neural acting takes, ASR review and lossless cue schedule.
No pitch shifting, speech truncation, or fallback to a robotic engine. Listening is still required.
"""
import argparse,hashlib,json,os,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
for folder in ('voice-lab','voice-svara','voice-qc','v2'):
    sys.path.insert(0,str(ROOT/folder))
from quality import wav_save,wav_read,master,invoke
from generate import decode_frames,START,END,STOP
from review import assess
from compile_story import compile_story
from timing import schedule,RATE

MODEL='kenpath/svara-tts-v1'
MODEL_REV='db8a02fc1e4eab827ff6dda5bed3b56d4d2dd51e'
GGUF='prasanacodes/svara-tts-v1-Q4_K_M-GGUF'
GGUF_REV='d3c7840f2594962ceeb15a0f38e8305b23a96962'
GGUF_FILE='svara-tts-v1-q4_k_m.gguf'
DECODER='hubertsiuzdak/snac_24khz'
DECODER_REV='d73ad176a12188fcf4f360ba3bf2c2fbbe8f58ec'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def make_models():
    import torch
    from huggingface_hub import hf_hub_download
    from llama_cpp import Llama
    from transformers import AutoTokenizer
    from snac import SNAC
    from faster_whisper import WhisperModel
    n=max(1,min(4,os.cpu_count() or 1))
    torch.set_num_threads(n);torch.set_num_interop_threads(1)
    path=hf_hub_download(GGUF,GGUF_FILE,revision=GGUF_REV)
    tok=AutoTokenizer.from_pretrained(MODEL,revision=MODEL_REV)
    llm=Llama(model_path=path,n_ctx=3072,n_threads=n,n_threads_batch=n,verbose=False)
    snac=SNAC.from_pretrained(DECODER,revision=DECODER_REV).cpu().eval()
    asr=WhisperModel('large-v3-turbo',device='cpu',compute_type='int8',cpu_threads=n,num_workers=1)
    def synth(text,gender,style,seed,temp):
        ids=[START]+tok(f'Hindi ({gender}): {text} <{style}>').input_ids+[128009,END]
        llm.set_seed(seed);gen=[]
        for token in llm.generate(ids,reset=True,temp=temp,top_p=.8,repeat_penalty=1.1):
            gen.append(token)
            if token==STOP or len(gen)>=1680:break
        if STOP not in gen:raise ValueError('No complete spoken terminator; rejected rather than truncated')
        frames=decode_frames(gen)
        with torch.inference_mode():
            y=snac.decode([torch.tensor(x.copy()).view(1,-1) for x in frames]).detach().squeeze().cpu().numpy()
        if y.size<RATE//2 or not np.isfinite(y).all():raise ValueError('Invalid synthesized waveform')
        return y
    def transcribe(path):
        seg,_=asr.transcribe(str(path),language='hi',task='transcribe',beam_size=5,condition_on_previous_text=False,temperature=0)
        return ' '.join(s.text.strip() for s in seg).strip()
    return synth,transcribe

def accepted(q):
    # Engineering screen, not a claim of exact pronunciation.
    return q['technical_pass'] and q['recognition']['cer'] is not None and q['recognition']['cer']<=.12 and q['recognition']['wer']<=.40

def rank(q):
    r=q['recognition'];return (not q['technical_pass'],r['cer'] if r['cer'] is not None else 10,r['wer'] if r['wer'] is not None else 10,q['attempt'])

def main():
    p=argparse.ArgumentParser();p.add_argument('--story',type=Path,default=ROOT/'v2/story.json');p.add_argument('--output',type=Path,required=True);p.add_argument('--max-takes',type=int,choices=[1,2,3],default=2);a=p.parse_args()
    story=compile_story(a.story)
    direction=json.loads((ROOT/'voice-production/direct.json').read_text(encoding='utf-8'))
    cues=story['dialogue_timeline'];notes=direction['cues']
    if len(notes)!=len(cues):raise ValueError('This directed audition needs the 11 original cues')
    out=a.output;out.mkdir(parents=True,exist_ok=True);(out/'takes').mkdir(exist_ok=True);(out/'cues').mkdir(exist_ok=True)
    synth,transcribe=make_models()
    records=[];waves=[]
    for idx,(cue,note) in enumerate(zip(cues,notes),1):
        cid=f'{idx:02d}';speaker=direction[cue['character']]
        if cid!=note['id']:raise ValueError('Incorrect director cue ID')
        print('Cue',cid,cue['character'],note['style'],flush=True)
        takes=[]
        for attempt in range(1,a.max_takes+1):
            tick=time.monotonic();seed=story['seed']+idx*1049+attempt
            temp=(.7,.52,.85)[attempt-1]
            raw=out/'takes'/f'{cid}-{attempt}-raw.wav';dst=out/'takes'/f'{cid}-{attempt}.wav'
            try:
                y=synth(cue['text'],speaker['gender'],note['style'],seed,temp)
                wav_save(raw,y,RATE);m=master(raw,dst)
                q={'attempt':attempt,'seed':seed,'temperature':temp,'file':str(dst.relative_to(out)),**m,'recognition':assess(cue['text'],transcribe(dst)),'seconds_to_generate_and_check':round(time.monotonic()-tick,2)}
                takes.append(q);print(json.dumps(q,ensure_ascii=False),flush=True)
                if accepted(q):break
            except ValueError as e:
                print('Rejected take',cid,attempt,str(e),flush=True)
        if not takes:raise RuntimeError('No valid take for cue '+cid)
        best=min(takes,key=rank);src=out/best['file'];x,sr=wav_read(src)
        if sr!=RATE:raise ValueError('Mismatched sample rate')
        dest=out/'cues'/f'{cid}.wav';dest.write_bytes(src.read_bytes())
        records.append({'id':cid,'scene_id':cue['scene_id'],'character':cue['character'],'text':cue['text'],'speaker':f'Hindi ({speaker["gender"]})','style':note['style'],'director_note':note['direction'],'selected_take':best,'all_takes':takes,'automated_screen_pass':accepted(best),'file':str(dest.relative_to(out)),'sha256':sha(dest)})
        waves.append(x)
        (out/'takes-progress.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    clock=schedule(story,[len(x) for x in waves])
    mix=np.zeros(clock['duration_samples'],dtype=np.float32)
    for q,x,r in zip(clock['cues'],waves,records):
        a0=q['start_sample'];b0=a0+len(x);mix[a0:b0]=x
        q.update(file=r['file'],sha256=r['sha256'],style=r['style'],automated_screen_pass=r['automated_screen_pass'])
    wav_save(out/'dialogue-only.wav',mix,RATE)
    invoke(['ffmpeg','-y','-loglevel','error','-i',out/'dialogue-only.wav','-c:a','libmp3lame','-b:a','128k',out/'dialogue-studio.mp3'])
    # Also provide continuous audition with a short pause between clips for convenient listening.
    consecutive=np.concatenate([v for x in waves for v in (x,np.zeros(round(.40*RATE),dtype=np.float32))])
    wav_save(out/'dialogue-audition.wav',consecutive,RATE)
    invoke(['ffmpeg','-y','-loglevel','error','-i',out/'dialogue-audition.wav','-c:a','libmp3lame','-b:a','128k',out/'dialogue-audition.mp3'])
    report={'format':'lwc-voice-pack-v1','source':'Svara neural Hindi','model':MODEL,'model_revision':MODEL_REV,'gguf':GGUF,'gguf_revision':GGUF_REV,'codec':DECODER,'codec_revision':DECODER_REV,'story_title':story['title'],'story_source_sha256':sha(a.story),'clock':clock,'takes':records,'automated_screen':'PASS' if all(r['automated_screen_pass'] for r in records) else 'REVIEW_REQUIRED','human_listening_required':True,'emotion_quality_certified':False}
    (out/'voice-pack.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Voice pack:',report['automated_screen'],'duration',clock['duration_samples']/RATE,'cues',len(records),flush=True)
if __name__=='__main__':main()
