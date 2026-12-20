"""Audio-only V8 preview with fresh, higher precision Svara neural takes.
No visual frame rendering. Use the same parser, role gaps, exact PCM clock QA
and V7 speech-first ambience mix as the production engine.
"""
import argparse,hashlib,json,math,os,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/p) for p in ('storytelling-v8','cinema-v7','motion-v6','studio','character-engine','v3','lip-sync','v2','voice-lab','voice-style-v2')]
from storytelling import parse_script,cues,role,gap,NARR_STYLES
from speech_clock import rows_qa
from story import compile_chapter,dump
from natural_motion import NaturalDirector
from soundstage import mix
from audition import natural_master,clean_frames,accepted,rank,measure,assess,wav_read,wav_save,invoke,RATE,START,END,STOP
SCRIPT="""शीर्षक: आधी रात की आहट
वाचन: चालू
वाचक-आवाज़: पुरुष
स्थान: कमरा
पात्र: तारा
वाचक [रहस्य]: आधी रात को तारा ने दरवाज़े पर एक आहट सुनी।
तारा [चिंतित]: कौन है? इतनी रात को?
वाचक [भावुक]: दरवाज़ा खोला, तो सामने उसका छोटा भाई खड़ा था।
स्थान: कमरा
पात्र: तारा
तारा [दयालु]: डरो मत। मैं तुम्हारे साथ हूँ।
वाचक [खुश]: तारा ने उसे गले लगा लिया। अब दोनों सुरक्षित थे।
"""
MODEL=dict(base='kenpath/svara-tts-v1',base_rev='db8a02fc1e4eab827ff6dda5bed3b56d4d2dd51e',quant='mradermacher/svara-tts-v1-GGUF',quant_rev='97a29a804ce4e369efa7a16bb4cf9e309300aa3e',filename='svara-tts-v1.Q8_0.gguf',codec='hubertsiuzdak/snac_24khz',codec_rev='d73ad176a12188fcf4f360ba3bf2c2fbbe8f58ec')
def models():
    import torch
    from huggingface_hub import hf_hub_download
    from llama_cpp import Llama
    from transformers import AutoTokenizer
    from snac import SNAC
    from faster_whisper import WhisperModel
    n=min(4,os.cpu_count() or 1);torch.set_num_threads(n);torch.set_num_interop_threads(1)
    tok=AutoTokenizer.from_pretrained(MODEL['base'],revision=MODEL['base_rev'])
    llm=Llama(model_path=hf_hub_download(MODEL['quant'],MODEL['filename'],revision=MODEL['quant_rev']),n_ctx=3072,n_threads=n,n_threads_batch=n,verbose=False)
    decoder=SNAC.from_pretrained(MODEL['codec'],revision=MODEL['codec_rev']).cpu().eval()
    asr=WhisperModel('large-v3-turbo',device='cpu',compute_type='int8',cpu_threads=n,num_workers=1)
    def synth(text,gender,style,seed,temp):
        ids=[START]+tok(f'Hindi ({gender.capitalize()}): {text} <{style}>').input_ids+[128009,END]
        llm.set_seed(seed);tokens=[]
        for token in llm.generate(ids,reset=True,temp=temp,top_p=.8,repeat_penalty=1.1):
            if token in (STOP,128262):break
            tokens.append(token)
            if len(tokens)>=1680:raise ValueError('No complete terminator, rejecting take')
        else:raise ValueError('Missing speech end marker')
        frames,tail=clean_frames(tokens)
        with torch.inference_mode():
            y=decoder.decode([torch.tensor(x.copy()).view(1,-1) for x in frames]).detach().squeeze().cpu().numpy()
        return y,tail
    def transcribe(path):
        seg,_=asr.transcribe(str(path),language='hi',task='transcribe',beam_size=5,condition_on_previous_text=False,temperature=0)
        return ' '.join(s.text.strip() for s in seg).strip()
    return synth,transcribe
def assemble(cfg,selected):
    allrows=[];cursor=0;directors=[]
    for sc in cfg['scenes']:
        start=round(.30*RATE);prev=None;scene=[]
        for q in cues(sc):
            x=selected[q['id']]
            start+=(round(gap(prev,q)*RATE) if prev else 0)+round(q.get('pause_before',0)*RATE)
            row={**q,'scene_id':sc['id'],'role':role(q),'wave':x,'start_sample':cursor+start,'end_sample':cursor+start+len(x),'local_start':start/RATE,'local_end':(start+len(x))/RATE}
            start+=len(x);scene.append(row);allrows.append(row);prev=q
        duration=max(3.,start/RATE+.30+sc.get('tail_pause',0))
        sc['start_sample']=cursor;sc['frames']=math.ceil(duration*cfg['fps']);sc['samples']=sc['frames']*(RATE//cfg['fps']);sc['duration']=sc['samples']/RATE
        sc['speech_rows']=scene;sc['rows']=[]
        directors.append(NaturalDirector(sc,[],cfg['characters'],cfg['seed']))
        cursor+=sc['samples']
    report=rows_qa(allrows,cursor)
    voice=np.zeros(cursor,np.float32)
    for r in allrows:voice[r['start_sample']:r['end_sample']]=r['wave']
    mixed,sound=mix(cfg,allrows,cursor,directors)
    if sound['status']!='PASS':raise RuntimeError('Soundstage QA failed')
    return voice,mixed,allrows,report,sound
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out;out.mkdir(exist_ok=True,parents=True);takes=out/'takes';takes.mkdir(exist_ok=True)
    raw,cat=parse_script(SCRIPT,width=360);dump(out/'catalog.json',cat);(out/'script.txt').write_text(SCRIPT,encoding='utf-8')
    # Distinct male narrator and female Tara; fixed casting seeds per role.
    print('Loading Q8 Svara and Hindi recognition once',flush=True)
    synth,transcribe=models();selected={};reports=[]
    for sc in raw['scenes']:
        for q in cues(sc):
            nar=role(q)=='narrator';gender=raw['narrator']['gender'] if nar else raw['voices'][q['character']]
            style=NARR_STYLES.get(q['emotion'],'chat')
            print('Cue',q['id'],role(q),gender,style,q['text'],flush=True)
            tries=[];errors=[]
            for i,temp in enumerate((.62,.50,.76),1):
                start=time.monotonic()
                seed=raw['seed']+(89131 if nar else 29139)+i
                try:
                    x,tail=synth(q['text'],gender,style,seed,temp);path=takes/f'{q["id"]}-{i}.wav'
                    rec=natural_master(x,path);rec.update(attempt=i,temp=temp,seed=seed,discarded_partial_codec_tokens=tail,recognition=assess(q['text'],transcribe(path)),prosody=measure(path),file=str(path.relative_to(out)),generation_s=round(time.monotonic()-start,2))
                    tries.append(rec);print(json.dumps(rec,ensure_ascii=False),flush=True)
                    if accepted(rec):break
                except ValueError as e:errors.append({'attempt':i,'error':str(e)});print('Rejected:',str(e),flush=True)
            if not tries:raise RuntimeError('No usable take: '+q['id'])
            best=min(tries,key=rank);x,sr=wav_read(out/best['file'])
            if sr!=RATE or not best['technical_pass']:raise RuntimeError('Invalid mastered audio')
            selected[q['id']]=x
            reports.append({'id':q['id'],'text':q['text'],'role':role(q),'speaker':'वाचक' if nar else 'तारा','gender':gender,'emotion':q['emotion'],'style':style,'selected':best,'technical_recognition_pass':accepted(best),'takes':tries,'errors':errors,'sha256':hashlib.sha256((out/best['file']).read_bytes()).hexdigest()})
            dump(out/'progress.json',reports)
    cfg,_=compile_chapter(raw,raw['scenes'],out/'catalog.json')
    dry,mixed,rows,clock,sound=assemble(cfg,selected)
    files=[('Living-Watercolor-V8-Voice-Only',dry),('Living-Watercolor-V8-Narrator-Demo',mixed)]
    for name,w in files:
        wav=out/(name+'.wav');wav_save(wav,w,RATE)
        # Constant-gain master preserves emotional dynamics; MP3 is lightweight for mobile.
        invoke(['ffmpeg','-y','-loglevel','error','-i',wav,'-c:a','libmp3lame','-b:a','128k',out/(name+'.mp3')]);wav.unlink()
    report={'status':'PASS' if all(r['technical_recognition_pass'] for r in reports) else 'REVIEW_REQUIRED','fresh_voice_generated':True,'video_rendered':False,'model':MODEL,'duration_seconds':len(dry)/RATE,'clock':clock,'soundstage':sound,'takes':reports,'timeline':[{k:r[k] for k in ('id','text','role','character','emotion','start_sample','end_sample')} for r in rows],'human_listening_required':True,'note':'Svara Q8 audition, not human certification; fixed gender/seed casting is not an identity embedding. No video rendered.'}
    dump(out/'V8-audio-demo-QA.json',report);print('DEMO SUMMARY',json.dumps({k:report[k] for k in ('status','duration_seconds','clock')},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
