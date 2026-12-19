#!/usr/bin/env python3
"""Bounded, reference-inspired Veena refinement; no subjective certification."""
import argparse,json,os,sys,time,statistics
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'voice-style-v2'))
from audition import natural_master,clean_frames,measure,assess,wav_save,wav_read,invoke,RATE,STOP
from quality import normalize_transcript
# Same original words; punctuation-only performance direction. Fixed speaker.
DIRECTION={
 '01':{'mood':'curiosity','text':'अरे! इस सुनसान रास्ते पर... किसकी लालटेन पड़ी है?','retry':'अरे! इस सुनसान रास्ते पर किसकी लालटेन पड़ी है?','span':(9.,15.)},
 '03':{'mood':'quiet reassurance','text':'डरो मत। मैं तुम्हारे साथ चलूँगी।','retry':'डरो मत... मैं तुम्हारे साथ चलूँगी।','span':(6.,12.)},
 '08':{'mood':'joyful discovery','text':'देखो! जुगनू... वे बस्ती की ओर जा रहे हैं।','retry':'देखो, जुगनू! वे बस्ती की ओर जा रहे हैं।','span':(8.,15.)},
 '11':{'mood':'gentle reflection','text':'कभी-कभी, छोटी सी रोशनी भी... रास्ता दिखा देती है।','retry':'कभी-कभी छोटी सी रोशनी भी रास्ता दिखा देती है।','span':(7.,13.)},
 '04':{'mood':'protective concern','text':'हवा बहुत तेज है। मेरे पास रहना।','retry':'हवा बहुत तेज है। मेरे पास रहना।','span':(7.,13.)},
 '07':{'mood':'surprise','text':'रुको! उधर पेड़ों के बीच देखो!','retry':'रुको। उधर पेड़ों के बीच देखो!','span':(8.,15.)},
}
TRAIN=('01','03','08','11');HOLDOUT=('04','07')
# Test only these engineering indices. We do not purport to score human emotion.
def distance(x,lo,hi,scale):
    if x is None:return 3.0
    return max(0.,lo-x,x-hi)/scale
def screen(q,d):
    r=q['recognition'];p=q['prosody']
    a=r.get('cer');w=r.get('wer')
    gates={
      'technical':bool(q['technical_pass']),
      'recognition':a is not None and a<=.10 and w is not None and w<=.40,
      'pitch_range':p['pitch_span_p90_p10_semitones'] is not None and d['span'][0]<=p['pitch_span_p90_p10_semitones']<=d['span'][1],
      'pitch_transition':p['pitch_step_p50_semitones'] is not None and .22<=p['pitch_step_p50_semitones']<=.52,
      'dynamics':p['active_rms_span_db'] is not None and 17.5<=p['active_rms_span_db']<=25.,
      'activity':.35<=p['active_fraction']<=.92,
    }
    # Recognition and signal quality must remain primary; the loss is not a percentage.
    cost=(0 if a is not None else 15)+6*(a if a is not None else 1)+.45*(w if w is not None else 1)
    cost+=.45*distance(p['pitch_span_p90_p10_semitones'],*d['span'],4)+.35*distance(p['pitch_step_p50_semitones'],.22,.52,.20)+.25*distance(p['active_rms_span_db'],17.5,25,4)
    return gates,round(cost,6)
def rank(q):
    g=q['gates'];return (not g['technical'],not g['recognition'],q['engineering_loss'],q['attempt'])
def validate_prompt(original,prompt):
    if normalize_transcript(original)!=normalize_transcript(prompt):raise ValueError('Punctuation-only direction violated')
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    out=a.output;out.mkdir(exist_ok=True,parents=True);(out/'takes').mkdir(exist_ok=True);(out/'cues').mkdir(exist_ok=True)
    import torch
    from huggingface_hub import hf_hub_download
    from transformers import AutoTokenizer
    from llama_cpp import Llama
    from snac import SNAC
    from faster_whisper import WhisperModel
    n=min(4,os.cpu_count() or 1);torch.set_num_threads(n);torch.set_num_interop_threads(1)
    # Pin to already tested public artifact versions; one load across all takes.
    base='maya-research/Veena';base_rev='8b770f9e69e6b35ef320d4cd70a99a4ab6dd022f'
    quant='Mungert/Veena-GGUF';quant_rev='3a10a20b3fa95fad626fa327069d9fbcf894f433';filename='Veena-q8_0.gguf'
    codec='hubertsiuzdak/snac_24khz';codec_rev='d73ad176a12188fcf4f360ba3bf2c2fbbe8f58ec'
    info={'model':base,'model_revision':base_rev,'gguf':quant,'gguf_revision':quant_rev,'gguf_file':filename,'codec':codec,'codec_revision':codec_rev,'speaker':'kavya'}
    print(json.dumps(info),flush=True)
    pack=json.loads((ROOT/'voice-assets/lost-lantern/voice-pack.json').read_text())
    byid={c['id']:c for c in pack['takes']}
    for cid,d in DIRECTION.items():
        for prompt in (d['text'],d['retry']):validate_prompt(byid[cid]['text'],prompt)
    tok=AutoTokenizer.from_pretrained(base,revision=base_rev)
    llm=Llama(model_path=hf_hub_download(quant,filename,revision=quant_rev),n_ctx=3072,n_threads=n,n_threads_batch=n,verbose=False)
    snac=SNAC.from_pretrained(codec,revision=codec_rev).cpu().eval()
    asr=WhisperModel('large-v3-turbo',device='cpu',compute_type='int8',cpu_threads=n,num_workers=1)
    rows=[];total=0
    for cid in (*TRAIN,*HOLDOUT):
        cue=byid[cid];d=DIRECTION[cid];attempts=[]
        for i in range(1,(3 if cid in TRAIN else 2)):
            total+=1
            tick=time.monotonic();prompt=d['text' if i==1 else 'retry']
            temp=.55 if i==1 else .34
            seed=20531+int(cid)*1163+i;llm.set_seed(seed)
            ids=[128259,*tok.encode(f'<spk_kavya> {prompt}',add_special_tokens=False),128260,128261,128257]
            print('Generate',cid,i,d['mood'],temp,flush=True)
            try:
                tokens=[]
                for token in llm.generate(ids,reset=True,temp=temp,top_p=.90,repeat_penalty=1.1):
                    if token in (STOP,128262):break
                    tokens.append(token)
                    if len(tokens)>=1680:raise ValueError('No speech end marker within token budget')
                else:raise ValueError('Missing speech end marker')
                frames,tail=clean_frames(tokens)
                with torch.inference_mode():
                    x=snac.decode([torch.tensor(f.copy()).view(1,-1) for f in frames]).detach().squeeze().cpu().numpy()
                dest=out/'takes'/f'{cid}-{i}.wav';q=natural_master(x,dest)
                seg,_=asr.transcribe(str(dest),language='hi',task='transcribe',beam_size=5,condition_on_previous_text=False,temperature=0)
                q.update(attempt=i,file=str(dest.relative_to(out)),prompt=prompt,seed=seed,temp=temp,discarded_partial_codec_tokens=tail,recognition=assess(cue['text'],' '.join(s.text.strip() for s in seg).strip()),prosody=measure(dest),seconds=round(time.monotonic()-tick,2))
                q['gates'],q['engineering_loss']=screen(q,d);attempts.append(q);print(json.dumps(q,ensure_ascii=False),flush=True)
                if all(q['gates'].values()):break
            except ValueError as e:
                print('Rejected',cid,i,str(e),flush=True)
        if not attempts:rows.append({'id':cid,'split':'development' if cid in TRAIN else 'holdout','text':cue['text'],'error':'no valid take'});continue
        best=min(attempts,key=rank);dst=out/'cues'/f'{cid}.wav';dst.write_bytes((out/best['file']).read_bytes())
        rows.append({'id':cid,'split':'development' if cid in TRAIN else 'holdout','text':cue['text'],'mood':d['mood'],'selected':best,'takes':attempts,'file':str(dst.relative_to(out)),'gate_pass':all(best['gates'].values())})
        (out/'progress.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    sel=[row for row in rows if 'selected' in row];scored=[r['selected']['recognition']['cer'] for r in sel if r['selected']['recognition']['cer'] is not None]
    med=lambda k:statistics.median(v for r in sel if (v:=r['selected']['prosody'].get(k)) is not None) if any(r['selected']['prosody'].get(k) is not None for r in sel) else None
    q={'info':info,'total_synthesis_attempts':total,'max_attempts':10,'clips':rows,'expected_clips':6,'synthesized':len(sel),'gates_pass_count':sum(r['gate_pass'] for r in sel),'recognition_pass_count':sum(r['selected']['gates']['recognition'] for r in sel),'mean_cer':statistics.mean(scored) if scored else None,'median_pitch_range':med('pitch_span_p90_p10_semitones'),'median_pitch_step':med('pitch_step_p50_semitones'),'median_dynamics':med('active_rms_span_db'),'human_listening_required':True,'perceived_90_percent_certified':False}
    (out/'refinement-QA.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n')
    for tag,rs in [('development',[r for r in sel if r['split']=='development']),('holdout',[r for r in sel if r['split']=='holdout']),('all',sel)]:
        if not rs:continue
        waves=[]
        for r in rs:
            x,sr=wav_read(out/r['file']);assert sr==RATE
            waves.extend([x,np.zeros(12000,dtype=np.float32)])
        p=out/f'{tag}-audition.wav';wav_save(p,np.concatenate(waves),RATE)
        invoke(['ffmpeg','-y','-loglevel','error','-i',p,'-c:a','libmp3lame','-b:a','128k',out/f'{tag}-audition.mp3'])
    print('SUMMARY',json.dumps({k:v for k,v in q.items() if k not in ['clips']}),flush=True)
    if not sel:raise RuntimeError('No valid synthesis output')
if __name__=='__main__':main()
