"""Opt-in fresh neural Hindi takes and one acoustic alignment model, no robot fallback."""
import copy,importlib.util,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'voice-lab'),str(ROOT/'voice-svara'),str(ROOT/'voice-qc'),str(ROOT/'lip-sync'),str(ROOT/'voice-production'),str(ROOT/'v3'),str(ROOT/'character-engine'),str(ROOT/'v2')]
from quality import wav_save,master
from review import assess
from align import align_cue,MODEL
from pipeline import RATE,dump
def load_voice():
    spec=importlib.util.spec_from_file_location('voice_production_studio',ROOT/'voice-production/studio.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def generate_alignment(raw,out,source):
    out.mkdir(parents=True,exist_ok=True)
    if not out.resolve().is_relative_to(ROOT):raise ValueError('Neural output must be under repository root for path validation')
    # A cached clip is allowed only if the exact text and same character match.
    cache={(q['character'],q['text']):q for q in source['cues']}
    pending=[(s,q) for s in raw['scenes'] for q in s['dialogue'] if (q['character'],q['text']) not in cache]
    if not pending:
        synth=transcribe=None
    else:
        voice=load_voice();synth,transcribe=voice.make_models()
    takes=[];paths={}
    styles={'happy':'happy','sad':'sad','worried':'fear','anger':'clear','wonder':'surprise','kind':'chat','calm':'chat','focused':'clear','curious':'surprise','cry':'sad'}
    for idx,(s,q) in enumerate(pending):
        actor=next(a for a in s['cast'] if a['character']==q['character']);gender=raw.get('voices',{}).get(q['character'],'male')
        if gender not in ('male','female'):raise ValueError('Unknown voice gender')
        style=styles[actor['emotion']];best=None
        for attempt,temp in enumerate((.70,.52),1):
            try:
                y=synth(q['text'],gender.capitalize(),style,raw['seed']+idx*1049+attempt,temp)
                src=out/f'{q["id"]}-{attempt}-raw.wav';dst=out/f'{q["id"]}-{attempt}.wav'
                wav_save(src,y,RATE);metrics=master(src,dst);rec=assess(q['text'],transcribe(dst))
                record={'id':q['id'],'attempt':attempt,'recognition':rec,**metrics}
                takes.append(record);dump(out/'voice-QA.json',takes)
                if voice.accepted(record):best=dst;break
            except ValueError as e:
                takes.append({'id':q['id'],'attempt':attempt,'error':str(e)});dump(out/'voice-QA.json',takes)
        if best is None:raise RuntimeError('Neural voice failed automatic technical/recognition screen for '+q['id'])
        paths[q['id']]=best
    if pending:
        # Load alignment only after synthesis completes, saving model memory.
        del synth,transcribe
        import gc;gc.collect()
        from transformers import Wav2Vec2Processor,Wav2Vec2ForCTC
        from phonemizer.backend import EspeakBackend
        rev=source['model_revision'];pr=Wav2Vec2Processor.from_pretrained(MODEL,revision=rev)
        m=Wav2Vec2ForCTC.from_pretrained(MODEL,revision=rev).eval();vocab=pr.tokenizer.get_vocab()
        backend=EspeakBackend('hi',preserve_punctuation=False,with_stress=False)
    cues=[]
    for s in raw['scenes']:
        for q in sorted(s['dialogue'],key=lambda q:q['at']):
            key=(q['character'],q['text']);old=cache.get(key)
            if old:
                result=copy.deepcopy(old)
            else:
                path=paths[q['id']];result=align_cue(path,q['text'],m,pr,backend,vocab,rev)
                result.update(file=str(path.resolve().relative_to(ROOT)),voice='Svara neural screened take')
                if result['review_required']:raise RuntimeError('Acoustic evidence requires manual review: '+q['id'])
            cues.append({**result,'id':q['id'],'scene_id':s['id'],'character':q['character'],'text':q['text']})
    return {**source,'cues':cues,'provenance':'Exact cached takes or fresh Svara neural speech with ASR gate and acoustic alignment. Subjective acting review remains required.'}
