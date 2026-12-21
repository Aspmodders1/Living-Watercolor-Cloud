"""Complete the episode without Gemini requests after a 429.
The last voice is deliberately off-screen and uncanny; use a free local
Hindi neural model while preserving the eight screened original voices.
Only actually visible speaking cues are acoustically phoneme-aligned."""
from pathlib import Path
import sys,json,shutil,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'voice-lab'),str(ROOT/'voice-qc'),str(ROOT/'voice-style-v2'),str(ROOT/'lip-sync')]
from quality import wav_read,wav_save
from audition import natural_master
from review import assess
from align import MODEL,align_cue
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    import torch,vachik
    from scipy.signal import resample_poly
    from math import gcd
    from faster_whisper import WhisperModel
    from transformers import Wav2Vec2Processor,Wav2Vec2ForCTC
    from phonemizer.backend import EspeakBackend
    torch.set_num_threads(4)
    prev=ROOT/'bandbox-prior-voice';out=ROOT/'bandbox-complete-voice';dest=out/'voices';dest.mkdir(parents=True,exist_ok=True)
    plan=json.loads((ROOT/'episode-bandbox/plan.json').read_text())
    qa=json.loads((prev/'voices/voice-QA.json').read_text());done={x['id']:x for x in qa['cues']}
    last=plan['scenes'][-1]['speech'][-1]
    tts=vachik.from_pretrained('viswamaicoe/vachik-bhava-indic-82M-full')
    # The uncanny warning is a second sound from the closed room. Native
    # Hindi male voice, no cloud requests, no imitation claim.
    a=np.asarray(tts(last['text'],voice='hi_psi_m'),np.float32)
    sr=int(tts.sample_rate);g=gcd(sr,24000)
    if sr!=24000:a=resample_poly(a,24000//g,sr//g)
    last_path=dest/'last-warning.wav';q=natural_master(a,last_path)
    del tts
    model=WhisperModel('large-v3-turbo',device='cpu',compute_type='int8',cpu_threads=4,num_workers=1)
    segments,_=model.transcribe(str(last_path),language='hi',task='transcribe',beam_size=5,condition_on_previous_text=False,temperature=0)
    recog=assess(last['text'],' '.join(s.text.strip() for s in segments));q['recognition']=recog
    (out/'fallback-QA.json').write_text(json.dumps(q,ensure_ascii=False,indent=2))
    print('Last warning offline voice:',json.dumps(q,ensure_ascii=False),flush=True)
    if not q['technical_pass'] or recog['cer'] is None or recog['cer']>.25:raise RuntimeError('Last line intelligibility requires review')
    del model
    import gc;gc.collect()
    source=json.loads((ROOT/'character-engine/demo-alignment.json').read_text())
    rev=source['model_revision'];pr=Wav2Vec2Processor.from_pretrained(MODEL,revision=rev);mdl=Wav2Vec2ForCTC.from_pretrained(MODEL,revision=rev).eval();vocab=pr.tokenizer.get_vocab()
    backend=EspeakBackend('hi',preserve_punctuation=False,with_stress=False)
    records=[]
    for i,s in enumerate(plan['scenes']):
        for j,c in enumerate(s['speech']):
            id=f's{i+1}-{j+1}'
            if id=='s1-1':
                p=dest/'hook.wav';shutil.copyfile(ROOT/'episode-bandbox/reviewed-hook.wav',p);voice='Leda'
            elif id=='s8-2':
                p=last_path;voice='Vachik hi_psi_m (off-screen)'
            else:
                r=done[id];key=r['key'];p=dest/(id+'.wav');shutil.copyfile(prev/'voices'/(key+'.wav'),p);voice=r['voice']
                quality=r.get('quality',{})
                assert quality.get('technical_pass') and quality['recognition']['cer']<=.19,id
            y,sr=wav_read(p);assert sr==24000
            if c['speaker'] in ('tara','maa'):
                result=align_cue(p,c['text'],mdl,pr,backend,vocab,rev)
                print('Aligned',id,result['phone_count'],result['mean_phone_posterior'],result['warnings'],flush=True)
            else:result={'sample_rate':24000,'samples':len(y),'segments':[],'source_sha256':sha(p),'review_required':False,'alignment_mode':'offscreen-no-visible-mouth'}
            result.update(id=id,scene_id=f's{i+1}',character=c['speaker'],text=c['text'],file=str(p.relative_to(ROOT)),voice=voice)
            records.append(result)
    (out/'alignment.json').write_text(json.dumps({'cues':records,'model_revision':rev},ensure_ascii=False,indent=2))
    (out/'prior-voice-QA.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2))
    reviews=[q['id'] for q in records if q.get('review_required')]
    if reviews:raise RuntimeError('Acoustic alignment requires review '+','.join(reviews))
    print('Nine complete lines; actual visible-speaker alignment passed',flush=True)
if __name__=='__main__':main()
