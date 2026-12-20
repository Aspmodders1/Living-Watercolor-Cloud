"""Svara voice integration: one fixed narrator casting, no narrator mouth track.
Only explicit neural render mode calls these heavy models; cached mode refuses unknown narration.
"""
import copy,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'studio'),str(ROOT/'voice-lab'),str(ROOT/'voice-svara'),str(ROOT/'voice-qc'),str(ROOT/'lip-sync'),str(ROOT/'voice-production'),str(ROOT/'v3'),str(ROOT/'character-engine'),str(ROOT/'v2')]
from quality import wav_save,wav_read,master
from review import assess
from align import align_cue,MODEL
from pipeline import RATE,dump
from speech import load_voice
from storytelling import cues,role,NARR_STYLES,NARRATOR
def cache_alignment(raw,source):
    # Narrator requires its own cached clips with exact text, role, gender and emotional direction.
    by_name={(c['character'],c['text']):c for c in source['cues'] if c['character']!=NARRATOR}
    generic={c['text']:c for c in source['cues'] if c['character']!=NARRATOR}
    nar={(c['text'],c.get('narrator_gender'),c.get('emotion')):c for c in source['cues'] if c['character']==NARRATOR}
    out=[];missing=[]
    for sc in raw['scenes']:
        for q in cues(sc):
            if role(q)=='narrator':hit=nar.get((q['text'],raw['narrator']['gender'],q['emotion']))
            else:hit=by_name.get((q['character'],q['text'])) or generic.get(q['text'])
            if not hit:missing.append(q['id']);continue
            out.append({**copy.deepcopy(hit),'id':q['id'],'scene_id':sc['id'],'character':q['character'],'text':q['text']})
    if missing:raise ValueError('Missing exact cached voice lines (including narrator); use explicit neural mode: '+', '.join(missing))
    return {**source,'cues':out,'provenance':'Exact text cache; character reassignment is provisional; narrator clips must match role, voice gender and emotion.'}

def generate_alignment(raw,out,source):
    out.mkdir(parents=True,exist_ok=True)
    if not out.resolve().is_relative_to(ROOT):raise ValueError('Output must be in repository')
    cast_cache={(c['character'],c['text']):c for c in source['cues'] if c['character']!=NARRATOR}
    nar_cache={(c['text'],c.get('narrator_gender'),c.get('emotion')):c for c in source['cues'] if c['character']==NARRATOR}
    records=[];pending=[];cache={}
    for sc in raw['scenes']:
        for q in cues(sc):
            if role(q)=='narrator':
                gender=raw['narrator']['gender'];e=q['emotion'];hit=nar_cache.get((q['text'],gender,e))
            else:
                gender=raw.get('voices',{}).get(q['character'],'male')
                a=next(a for a in sc['cast'] if a['character']==q['character']);e=q.get('emotion',a['emotion'])
                hit=cast_cache.get((q['character'],q['text']))
            if hit:cache[q['id']]=copy.deepcopy(hit)
            else:pending.append((sc,q,gender,e))
    paths={};takes=[]
    if pending:
        voice=load_voice();synth,transcribe=voice.make_models()
        for i,(sc,q,gender,e) in enumerate(pending):
            is_nar=role(q)=='narrator';style=NARR_STYLES.get(e,{'cry':'sad'}.get(e,'chat'))
            # Fixed per-role casting/seed across narrator turns. This TTS does not
            # expose a verified speaker embedding, so timbre still needs listening review.
            base=raw['seed']+89131 if is_nar else raw['seed']+i*1049
            for attempt,temp in enumerate((.62,.50) if is_nar else (.70,.52),1):
                src=out/f'{q["id"]}-{attempt}-raw.wav';dst=out/f'{q["id"]}-{attempt}.wav'
                try:
                    wav_save(src,synth(q['text'],gender.capitalize(),style,base+attempt,temp),RATE)
                    record={'id':q['id'],'role':role(q),'emotion':e,'gender':gender,'attempt':attempt,'style':style}
                    record.update(master(src,dst));record['recognition']=assess(q['text'],transcribe(dst))
                    takes.append(record);dump(out/'voice-QA.json',takes)
                    if voice.accepted(record):paths[q['id']]=(dst,gender,e);break
                except ValueError as err:
                    takes.append({'id':q['id'],'attempt':attempt,'error':str(err)});dump(out/'voice-QA.json',takes)
            if q['id'] not in paths:raise RuntimeError('Neural voice failed screen: '+q['id'])
        del synth,transcribe
        import gc;gc.collect()
    need_alignment=any(role(q)=='character' for _,q,_,_ in pending)
    if need_alignment:
        from transformers import Wav2Vec2Processor,Wav2Vec2ForCTC
        from phonemizer.backend import EspeakBackend
        rev=source['model_revision'];pr=Wav2Vec2Processor.from_pretrained(MODEL,revision=rev)
        m=Wav2Vec2ForCTC.from_pretrained(MODEL,revision=rev).eval();vocab=pr.tokenizer.get_vocab()
        backend=EspeakBackend('hi',preserve_punctuation=False,with_stress=False)
    for sc in raw['scenes']:
        for q in cues(sc):
            if q['id'] in cache:result=cache[q['id']]
            else:
                path,gender,e=paths[q['id']]
                if role(q)=='narrator':
                    x,sr=wav_read(path)
                    if sr!=RATE:raise ValueError('Narrator PCM sample rate mismatch')
                    result={'samples':len(x),'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'segments':[],'narrator_gender':gender,'emotion':e,
                            'review_required':False,'voice':'Svara narrator ASR-screened; no on-screen viseme','human_listening_required':True}
                else:
                    result=align_cue(path,q['text'],m,pr,backend,vocab,rev)
                    if result['review_required']:raise RuntimeError('Acoustic evidence requires review: '+q['id'])
                    result['voice']='Svara neural screened take'
                result['file']=str(path.resolve().relative_to(ROOT))
            records.append({**result,'id':q['id'],'scene_id':sc['id'],'character':q['character'],'text':q['text'],'role':role(q)})
    return {**source,'cues':records,'provenance':'Svara neural screened takes, separate off-screen narrator, exact PCM clock; human acting review required.'}
