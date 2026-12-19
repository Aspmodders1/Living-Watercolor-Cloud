#!/usr/bin/env python3
"""Experimental reference-inspired Hindi acting. No reference audio/text is uploaded.
Compare same original dialogue across two neural engines; never certify acting from ASR.
"""
import argparse, json, os, sys, time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
for folder in ('voice-lab','voice-svara','voice-qc'):
    sys.path.insert(0,str(ROOT/folder))
from quality import wav_save,wav_read,metrics,invoke
from generate import decode_frames,START,END,STOP,HEAD,AUDIO
from review import assess
from prosody import measure
RATE=24000
MODELS={
 'svara-q8':('kenpath/svara-tts-v1','mradermacher/svara-tts-v1-GGUF','svara-tts-v1.Q8_0.gguf'),
 'veena-q8':('maya-research/Veena','Mungert/Veena-GGUF','Veena-q8_0.gguf')
}
CUES=('01','03','08','11')
def natural_master(y,dst):
    """Constant gain, gentle end fades, no compression, pitch shifting, time warp, or internal silence deletion."""
    y=np.asarray(y,dtype=np.float32).reshape(-1)
    if len(y)<RATE*.5 or not np.isfinite(y).all():raise ValueError('Invalid source')
    k=480;n=len(y)//k;rms=np.sqrt(np.mean(y[:n*k].reshape(n,k)**2,axis=1))
    peak=float(np.max(np.abs(y)))
    active=np.flatnonzero(rms>max(.003,peak*.015))
    if not len(active):raise ValueError('No active audio')
    y=y[max(0,active[0]*k-2880):min(len(y),(active[-1]+1)*k+4320)].copy()
    fade=min(288,len(y)//2);y[:fade]*=np.linspace(0,1,fade);y[-fade:]*=np.linspace(1,0,fade)
    gain=min(10**(-19.5/20)/max(float(np.sqrt(np.mean(y*y))),1e-9),10**(-1/20)/max(float(np.max(np.abs(y))),1e-9))
    wav_save(dst,y*gain,RATE)
    q=metrics(dst)
    q['gain_db']=round(float(20*np.log10(gain)),3)
    q['technical_pass']=bool(.5<=q['duration_s']<=20 and q['clipped_samples']==0 and q['peak_dbfs']<=-.7 and q['rms_dbfs']>-36 and q['active_fraction']>=.12)
    return q
def clean_frames(tokens):
    # Svara may emit the speech-start marker before its audio IDs. Remove only
    # that framing marker and a valid partial *final codec frame* (never words).
    # All complete frames and the remaining tail must be in their own codebook.
    if HEAD in tokens:
        marker=len(tokens)-1-tokens[::-1].index(HEAD)
        if any(t>=AUDIO for t in tokens[:marker]):raise ValueError('Repeated speech start inside audio')
        tokens=tokens[marker+1:]
    tail=len(tokens)%7
    if tail:
        for j,t in enumerate(tokens[-tail:]):
            if not AUDIO+4096*j<=t<AUDIO+4096*(j+1):raise ValueError('Invalid final partial frame')
    return decode_frames(tokens),tail

def accepted(q):
    r=q['recognition']
    return bool(q['technical_pass'] and r['cer'] is not None and r['cer']<=.12 and r['wer']<=.4)
def rank(q):
    r=q['recognition']
    return (not accepted(q),not q['technical_pass'],r['cer'] if r['cer'] is not None else 10,r['wer'] if r['wer'] is not None else 10,q['attempt'])
def main():
    p=argparse.ArgumentParser();p.add_argument('--backend',choices=MODELS,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output;out.mkdir(parents=True,exist_ok=True);(out/'takes').mkdir(exist_ok=True);(out/'cues').mkdir(exist_ok=True)
    import torch
    from huggingface_hub import HfApi,hf_hub_download
    from llama_cpp import Llama
    from transformers import AutoTokenizer
    from snac import SNAC
    from faster_whisper import WhisperModel
    n=max(1,min(4,os.cpu_count() or 1));torch.set_num_threads(n);torch.set_num_interop_threads(1)
    base,quant,filename=MODELS[a.backend];api=HfApi()
    base_rev=api.model_info(base).sha;quant_rev=api.model_info(quant).sha
    codec='hubertsiuzdak/snac_24khz';codec_rev=api.model_info(codec).sha
    info={'base':base,'base_rev':base_rev,'quant':quant,'quant_rev':quant_rev,'filename':filename,'codec':codec,'codec_rev':codec_rev}
    print(json.dumps(info),flush=True)
    path=hf_hub_download(quant,filename,revision=quant_rev)
    tok=AutoTokenizer.from_pretrained(base,revision=base_rev)
    llm=Llama(model_path=path,n_ctx=3072,n_threads=n,n_threads_batch=n,verbose=False)
    snac=SNAC.from_pretrained(codec,revision=codec_rev).cpu().eval()
    asr=WhisperModel('large-v3-turbo',device='cpu',compute_type='int8',cpu_threads=n,num_workers=1)
    pack_path=ROOT/'voice-assets/lost-lantern/voice-pack.json'
    baseline=json.loads(pack_path.read_text(encoding='utf-8'))
    rows=[];audio=[];old_audio=[]
    for cue in [c for c in baseline['takes'] if c['id'] in CUES]:
        cid=cue['id'];text=cue['text'];oldpath=pack_path.parent/cue['file']
        print('Generating',cid, cue['style'],flush=True)
        attempts=[]
        for attempt in (1,2):
            tick=time.monotonic()
            if a.backend=='veena-q8':
                speaker='kavya'
                # Official Veena speaker token and control framing; punctuation controls rhythm implicitly.
                ids=[128259,*tok.encode(f'<spk_{speaker}> {text}',add_special_tokens=False),128260,128261,128257]
                temp=(.4,.60)[attempt-1];top_p=.9;repeat=1.1
            else:
                speaker='Hindi (Female)'
                ids=[START]+tok(f'{speaker}: {text} <{cue["style"]}>').input_ids+[128009,END]
                temp=(.65,.50)[attempt-1];top_p=.8;repeat=1.1
            try:
                seed=108+int(cid)*1049+attempt
                llm.set_seed(seed);tokens=[]
                for token in llm.generate(ids,reset=True,temp=temp,top_p=top_p,repeat_penalty=repeat):
                    if token in (STOP,128262):break
                    tokens.append(token)
                    if len(tokens)>=1680:raise ValueError('Max length without end marker; not truncating')
                else:raise ValueError('Missing speech end marker')
                frames,tail=clean_frames(tokens)
                with torch.inference_mode():
                    y=snac.decode([torch.tensor(x.copy()).view(1,-1) for x in frames]).detach().squeeze().cpu().numpy()
                raw=out/'takes'/f'{cid}-{attempt}-raw.wav';dst=out/'takes'/f'{cid}-{attempt}.wav'
                wav_save(raw,y,RATE)
                q=natural_master(y,dst)
                seg,_=asr.transcribe(str(dst),language='hi',task='transcribe',beam_size=5,condition_on_previous_text=False,temperature=0)
                pred=' '.join(s.text.strip() for s in seg).strip()
                q.update(discarded_partial_codec_tokens=tail,attempt=attempt,seed=seed,temperature=temp,speaker=speaker,file=str(dst.relative_to(out)),recognition=assess(text,pred),prosody=measure(dst),generation_s=round(time.monotonic()-tick,2))
                attempts.append(q);print(json.dumps(q,ensure_ascii=False),flush=True)
                if accepted(q):break
            except ValueError as e:print('Rejected',cid,attempt,str(e),flush=True)
        if not attempts:
            rows.append({'id':cid,'text':text,'error':'no valid take'});continue
        best=min(attempts,key=rank)
        dst=out/'cues'/f'{cid}.wav';dst.write_bytes((out/best['file']).read_bytes())
        rows.append({'id':cid,'text':text,'director_note':cue['director_note'],'selected':best,'screen_pass':accepted(best),'attempts':attempts,'baseline_prosody':measure(oldpath),'baseline_recognition':cue['selected_take']['recognition']})
        x,_=wav_read(dst);old,_=wav_read(oldpath)
        audio.extend([x,np.zeros(round(.5*RATE),dtype=np.float32)])
        old_audio.extend([old,np.zeros(round(.5*RATE),dtype=np.float32)])
        (out/'progress.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    report={'backend':a.backend,'model':info,'cues':rows,'screen_pass':sum(r.get('screen_pass',False) for r in rows),'total':len(CUES),'human_listening_required':True,'emotion_quality_certified':False,'notes':'Measurements describe audio, not subjective naturalness. Same script baseline; not matched to private reference.'}
    (out/'audition-QA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    if not audio:raise RuntimeError('No valid audio')
    for name,parts in [('audition',audio),('baseline',old_audio)]:
        wav_save(out/(name+'.wav'),np.concatenate(parts),RATE)
        invoke(['ffmpeg','-y','-loglevel','error','-i',out/(name+'.wav'),'-c:a','libmp3lame','-b:a','128k',out/(name+'.mp3')])
    print('Final',report['screen_pass'],'/',report['total'],flush=True)
if __name__=='__main__':main()
