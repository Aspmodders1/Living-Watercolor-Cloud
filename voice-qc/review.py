#!/usr/bin/env python3
"""Two independent ASR checks for Hindi auditions; no reference hints or subjective claims."""
import argparse,json,sys,unicodedata
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'voice-lab'))
from quality import wav_read,invoke,cer

CTC="harshit345/xlsr-53-wav2vec-hi"
WHISPER="large-v3-turbo"

def words(t):
    t=unicodedata.normalize('NFC',t)
    return ''.join(' ' if unicodedata.category(c).startswith('P') else c for c in t).split()

def error(a,b):
    p=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        q=[i]
        for j,y in enumerate(b,1):q.append(min(p[j]+1,q[-1]+1,p[j-1]+int(x!=y)))
        p=q
    return round(p[-1]/max(1,len(a)),4)

def devanagari_share(s):
    a=[c for c in s if unicodedata.category(c)[0] in ('L','M')]
    return round(sum('\u0900'<=c<='\u097f' for c in a)/max(1,len(a)),3)

def assess(ref,pred):
    # Don't count a translated or alternate-script output as proof of a voice error.
    share=devanagari_share(pred)
    return {'transcript':pred,'devanagari_share':share,'cer':cer(ref,pred) if share>=.8 else None,
            'wer':error(words(ref),words(pred)) if share>=.8 else None}

def main():
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--decoder',choices=['ctc','whisper'],required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    if a.decoder=='ctc':
        import torch,torchaudio
        from transformers import AutoProcessor,AutoModelForCTC
        from huggingface_hub import HfApi
        torch.set_num_threads(4);torch.set_num_interop_threads(1)
        rev=HfApi().model_info(CTC).sha
        processor=AutoProcessor.from_pretrained(CTC,revision=rev);model=AutoModelForCTC.from_pretrained(CTC,revision=rev).eval()
        def transcribe(path):
            x,sr=wav_read(path)
            y=torchaudio.functional.resample(torch.tensor(x),sr,16000).numpy()
            inputs=processor(y,sampling_rate=16000,return_tensors='pt')
            with torch.inference_mode(): logits=model(**inputs).logits
            return processor.batch_decode(logits.argmax(-1))[0].strip()
        model_name=CTC+'@'+rev
    else:
        from faster_whisper import WhisperModel
        model=WhisperModel(WHISPER,device='cpu',compute_type='int8',cpu_threads=4,num_workers=1)
        def transcribe(path):
            seg,_=model.transcribe(str(path),language='hi',task='transcribe',beam_size=5,condition_on_previous_text=False,temperature=0)
            return ' '.join(s.text.strip() for s in seg).strip()
        model_name='faster-whisper '+WHISPER
    clips=json.loads((ROOT/'voice-lab/audition.json').read_text())['clips']
    report={'decoder':model_name,'results':{},'notes':'Recognition errors are possible. Non-Devanagari text is unscored; do not infer an acoustic mistake from script alone. No transcript prompting. No emotion assessment.'}
    for backend in ['espeak','vachik','chatterbox','svara']:
        rows=[]
        for c in clips:
            path=a.inputs/backend/(c['id']+'.wav')
            if not path.is_file(): raise FileNotFoundError(path)
            pred=transcribe(path);r={'id':c['id'],'expected':c['text'],**assess(c['text'],pred)}
            rows.append(r);print(backend,json.dumps(r,ensure_ascii=False),flush=True)
        scored=[r['cer'] for r in rows if r['cer'] is not None]
        report['results'][backend]={'clips':rows,'scored_clips':len(scored),'mean_cer':round(sum(scored)/len(scored),4) if scored else None}
    path=a.output/(a.decoder+'-review.json');path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
