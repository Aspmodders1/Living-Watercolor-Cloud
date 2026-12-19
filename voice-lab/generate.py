#!/usr/bin/env python3
"""Generate a bounded Hindi voice audition with genuine neural TTS. Never falls back silently."""
import argparse,json,os,random,time,traceback
from pathlib import Path
import numpy as np
from quality import wav_save, wav_read, master, invoke, metrics
HERE=Path(__file__).resolve().parent
MODELS={'vachik':'viswamaicoe/vachik-bhava-indic-82M-full','chatterbox':'ResembleAI/chatterbox (Multilingual V3)','espeak':'eSpeak NG (old baseline)'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--backend',choices=MODELS,required=True);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output;out.mkdir(parents=True,exist_ok=True)
    cfg=json.loads((HERE/'audition.json').read_text(encoding='utf-8'));print('Voice model:',MODELS[a.backend],flush=True)
    if a.backend=='vachik':
        import torch,vachik
        torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1)
        tts=vachik.from_pretrained(MODELS['vachik'])
        print('Loaded native Hindi voice model',flush=True)
    elif a.backend=='chatterbox':
        import torch
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1)
        tts=ChatterboxMultilingualTTS.from_pretrained(device='cpu',t3_model='v3')
        print('Loaded V3 multilingual neural TTS with built-in voice',flush=True)
    reports=[];audio=[]
    for clip in cfg['clips']:
        id=clip['id'];raw=out/(id+'-raw.wav');dst=out/(id+'.wav')
        print('Generating',id,flush=True);t=time.monotonic()
        if a.backend=='vachik':
            x=tts(clip['text'],voice=clip['vachik_voice']);sr=int(tts.sample_rate);wav_save(raw,np.asarray(x),sr)
            control={'speaker':clip['vachik_voice'],'emotion_control':'Fixed speaker style and text punctuation; not direct emotion tokens'}
        elif a.backend=='chatterbox':
            torch.manual_seed(clip['seed']);random.seed(clip['seed']);np.random.seed(clip['seed'])
            x=tts.generate(clip['text'],language_id='hi',exaggeration=clip['exaggeration'],cfg_weight=clip['cfg']);sr=int(tts.sr)
            wav_save(raw,x.detach().cpu().numpy(),sr);control={'speaker':'built-in (single voice audition)','exaggeration':clip['exaggeration'],'cfg_weight':clip['cfg'],'emotion_control':'Intensity + punctuation (not a categorical emotion selector)'}
        else:
            from tempfile import TemporaryDirectory
            with TemporaryDirectory() as d:
                p0=Path(d)/'t.wav';variant='f3' if clip['role']=='meera' else 'm3'
                invoke(['espeak-ng','-v','hi+'+variant,'-s','150','-w',p0,clip['text']])
                invoke(['ffmpeg','-y','-loglevel','error','-i',p0,'-ar','24000','-ac','1',raw])
            control={'speaker':variant,'emotion_control':'Legacy robotic baseline'}
        m=master(raw,dst);m.update(id=id,role=clip['role'],requested_emotion=clip['emotion'],text=clip['text'],director_note=clip['director_note'],backend=a.backend,model=MODELS[a.backend],control=control,synthesis_s=round(time.monotonic()-t,2))
        reports.append(m);print(json.dumps(m,ensure_ascii=False),flush=True)
        xx,sr=wav_read(dst);assert sr==24000;audio.extend([xx,np.zeros(14400,dtype=np.float32)])
    wav_save(out/'audition.wav',np.concatenate(audio),24000)
    invoke(['ffmpeg','-y','-loglevel','error','-i',out/'audition.wav','-c:a','libmp3lame','-b:a','128k',out/'audition.mp3'])
    status='PASS' if len(reports)==len(cfg['clips']) and all(x['technical_pass'] for x in reports) else 'FAIL'
    report={'backend':a.backend,'model':MODELS[a.backend],'clips':reports,'technical_QA':status,'human_listening_required':True,'emotion_quality_certified':False}
    (out/'technical-QA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print('Technical QA:',status,'; emotion listening approval still required.',flush=True)
    if status!='PASS':raise SystemExit(1)
if __name__=='__main__':main()
