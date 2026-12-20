"""V9 Google TTS production speech. Explicit provider, stable named voices,
content-addressed verified audio cache, bounded API usage, acoustic Hindi alignment.
"""
import copy,hashlib,json,os,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/p) for p in ('storytelling-v8','cinema-v7','motion-v6','studio','character-engine','v3','lip-sync','v2','voice-lab','voice-style-v2','voice-qc','voice-google')]
from storytelling import parse_script,cues,role,NARRATOR,canonical
from google_tts import generate,GoogleTTSError,MODEL as TTS_MODEL,payload,EMOTION
from quality import wav_read
from audition import natural_master,accepted,assess
from align import MODEL as ALIGN_MODEL,align_cue
from pipeline import RATE,dump

# Keep previous approved emotional directions exactly compatible. Only improve
# the kind/reassurance prompt that was flagged by the previous recognition test.
EMOTION['kind']='Warm and sincerely reassuring, with gentle clarity. Speak each Hindi word distinctly and naturally, with brief punctuation pauses; never blend or skip words.'
ALLOWED=('Charon','Kore','Puck','Orus','Leda','Aoede','Zephyr','Iapetus')
MALE=('Puck','Orus','Iapetus','Charon')
FEMALE=('Kore','Leda','Aoede','Zephyr')
FORMAT='lwc-google-pcm-cache-v1'
MASTER_RECIPE='natural-master-v2-24k-pcm16'
DEMO_CACHE=ROOT/'voice-assets/google-v9-demo'

def parse_google_script(text,**kwargs):
    lines=[];explicit={};nar=None;has_mode=False;times={};scene_index=-1
    for line in text.splitlines():
        if ':' not in line:lines.append(line);continue
        k,v=(s.strip() for s in line.split(':',1));key=canonical(k)
        if key in ('स्थान','scene'):scene_index+=1
        if key in ('समय','time-of-day'):
            if scene_index<0:raise ValueError('Time of day must follow an explicit स्थान: scene')
            value={'रात':'night','सुबह':'morning','दिन':'day','शाम':'evening','night':'night','morning':'morning','day':'day','evening':'evening'}.get(canonical(v))
            if value is None:raise ValueError('Time of day: रात / सुबह / दिन / शाम')
            if scene_index in times and times[scene_index]!=value:raise ValueError('Conflicting scene time of day')
            times[scene_index]=value;continue
        if key in ('गूगल-वाचक','google-narrator'):
            if nar is not None and nar!=v:raise ValueError('Conflicting narrator voice selections')
            nar=v;continue
        if key in ('गूगल-आवाज़','google-voice'):
            p=[x.strip() for x in v.split(',')]
            if len(p)!=2 or not p[0]:raise ValueError('Google voice: name, voice')
            label=canonical(p[0])
            if label in explicit and explicit[label]!=p[1]:raise ValueError('Conflicting actor voice selections')
            explicit[label]=p[1];continue
        has_mode|=key in ('वाचन','narration-mode')
        lines.append(line)
    if not has_mode:lines.insert(0,'वाचन: चालू')
    raw,cat=parse_script('\n'.join(lines),**kwargs)
    for i,value in times.items():raw['scenes'][i]['time_of_day']=value
    profiles=cat['profiles'];names={canonical(p['name']):k for k,p in profiles.items()};names.update({canonical(k):k for k in profiles})
    spoken=list(dict.fromkeys(q['character'] for s in raw['scenes'] for q in cues(s)))
    mapping={};used=set()
    if NARRATOR in spoken:
        narrator=nar or ('Charon' if raw['narrator']['gender']=='male' else 'Aoede')
        if narrator not in ALLOWED:raise ValueError('Unknown Google narrator voice')
        mapping[NARRATOR]=narrator;used.add(narrator)
    for label,voice in explicit.items():
        cid=names.get(label)
        if cid not in spoken:raise ValueError('Google voice selection must match a speaking actor: '+label)
        if voice not in ALLOWED or voice in used:raise ValueError('Unknown or duplicate Google voice: '+voice)
        mapping[cid]=voice;used.add(voice)
    for cid in spoken:
        if cid in mapping:continue
        options=FEMALE if raw['voices'].get(cid)=='female' else MALE
        voice=next((v for v in options if v not in used),None)
        if voice is None:raise ValueError('Not enough distinct Google voices; explicitly assign an unused voice or split story')
        mapping[cid]=voice;used.add(voice)
    raw['google_cast']=mapping;raw['voice_provider']='google';raw['engine']='V9'
    return raw,cat

def cue_spec(q,raw):
    voice=raw['google_cast'][q['character']]
    # Fingerprint the full effective request incl. exact text, role, voice and
    # emotion, plus mastering version and actor ID. No text-only recasting.
    return {'format':FORMAT,'master_recipe':MASTER_RECIPE,'character':q['character'],'role':role(q),'text':q['text'],'emotion':q.get('emotion','calm'),'voice':voice,'model':TTS_MODEL,
            'request':payload(q['text'],voice,q.get('emotion','calm'),role(q))}
def digest(data):return hashlib.sha256(data).hexdigest()
def fingerprint(spec):return digest(json.dumps(spec,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
def read_cache(root,spec):
    key=fingerprint(spec);wav=root/(key+'.wav');meta=root/(key+'.json')
    if not wav.is_file() or not meta.is_file():return None
    try:
        rec=json.loads(meta.read_text());x,sr=wav_read(wav)
        if rec['spec']!=spec or rec['sha256']!=digest(wav.read_bytes()) or rec['samples']!=len(x) or sr!=RATE or not rec['recognition_pass'] or not accepted(rec['quality']):return None
        return wav,rec
    except (OSError,ValueError,KeyError,TypeError,EOFError):return None
def write_cache(root,spec,wav,quality):
    if not accepted(quality):raise ValueError('Only screened audio enters cache')
    x,sr=wav_read(wav)
    if sr!=RATE:raise ValueError('Invalid cache PCM rate')
    root.mkdir(parents=True,exist_ok=True);key=fingerprint(spec)
    dest=root/(key+'.wav');meta=root/(key+'.json')
    rec={'spec':spec,'sha256':digest(wav.read_bytes()),'samples':len(x),'recognition_pass':True,'quality':quality}
    shutil.copyfile(wav,dest);dump(meta,rec)
    return dest,rec

def plan(raw,cache_root):
    work=[];seen=set()
    for sc in raw['scenes']:
        for q in cues(sc):
            spec=cue_spec(q,raw);key=fingerprint(spec)
            hit=read_cache(cache_root,spec) or read_cache(DEMO_CACHE,spec)
            work.append((sc,q,spec,key,hit))
    return work

def generate_alignment(raw,out,source,cache_root=None,max_new=8):
    out.mkdir(parents=True,exist_ok=True);cache_root=cache_root or ROOT/'.lwc-google-cache'
    if not out.resolve().is_relative_to(ROOT) or not cache_root.resolve().is_relative_to(ROOT):raise ValueError('Voice output/cache must stay in repository')
    if not 0<=max_new<=12:raise ValueError('API limit must be 0–12')
    work=plan(raw,cache_root)
    need={key for _,_,_,key,hit in work if not hit}
    if len(need)>max_new:raise ValueError(f'{len(need)} uncached cues exceed this job’s {max_new} new-request cap; split script or reuse cache')
    if need and not os.environ.get('GEMINI_API_KEY','').strip():raise RuntimeError('GEMINI_API_KEY not configured')
    progress=[];selected={};requests=0;last=0
    screen=None
    def recognise(path,text):
        nonlocal screen
        if screen is None:
            from faster_whisper import WhisperModel
            screen=WhisperModel('large-v3-turbo',device='cpu',compute_type='int8',cpu_threads=min(4,os.cpu_count() or 1),num_workers=1)
        seg,_=screen.transcribe(str(path),language='hi',task='transcribe',beam_size=5,condition_on_previous_text=False,temperature=0)
        return assess(text,' '.join(s.text.strip() for s in seg).strip())
    for sc,q,spec,key,hit in work:
        if key in selected:continue
        if hit:
            selected[key]=hit;progress.append({'key':key,'id':q['id'],'source':'verified-cache','voice':spec['voice'],'recognition':hit[1]['quality']['recognition']})
        else:
            src=out/(key+'-raw.wav');dst=out/(key+'.wav')
            for attempt in (1,2):
                remaining=len(need-{key}) # Reserve at least one request for every other missing cue.
                if requests>=max_new or (attempt==2 and requests+remaining>=max_new):break
                if last:time.sleep(max(0,21-(time.monotonic()-last)))
                last=time.monotonic();requests+=1
                print('Google request',requests,'/',max_new,q['id'],spec['voice'],flush=True)
                try:src.write_bytes(generate(q['text'],spec['voice'],spec['emotion'],spec['role']))
                except GoogleTTSError as e:
                    dump(out/'voice-QA.json',{'status':'STOPPED','requests':requests,'error':{'status':e.status,'kind':e.kind},'cues':progress});raise
                x,sr=wav_read(src);quality=natural_master(x,dst);quality.update(attempt=attempt,recognition=recognise(dst,q['text']))
                progress.append({'key':key,'id':q['id'],'source':'new-google','voice':spec['voice'],'quality':quality})
                dump(out/'voice-QA.json',{'status':'RUNNING','requests':requests,'cues':progress})
                if accepted(quality):
                    selected[key]=write_cache(cache_root,spec,dst,quality);need.discard(key);break
            if key not in selected:raise RuntimeError('Google voice recognition or signal quality requires review: '+q['id'])
        dump(out/'voice-QA.json',{'status':'RUNNING','requests':requests,'cues':progress})
    del screen
    import gc;gc.collect()
    # Reuse the unchanged V3 actual acoustic aligner with pinned model, not guessed phonemes.
    if any(role(q)=='character' for _,q,_,_,_ in work):
        import torch
        from transformers import Wav2Vec2Processor,Wav2Vec2ForCTC
        from phonemizer.backend import EspeakBackend
        torch.set_num_threads(min(4,os.cpu_count() or 1))
        rev=source['model_revision'];pr=Wav2Vec2Processor.from_pretrained(ALIGN_MODEL,revision=rev)
        mdl=Wav2Vec2ForCTC.from_pretrained(ALIGN_MODEL,revision=rev).eval();vocab=pr.tokenizer.get_vocab()
        backend=EspeakBackend('hi',preserve_punctuation=False,with_stress=False)
    records=[];aligned={}
    for sc,q,spec,key,_ in work:
        wav,rec=selected[key]
        # Store one verified copy with artifact-safe path. V8 hashes it again before render.
        dest=out/(key+'.wav')
        if dest.resolve()!=wav.resolve():shutil.copyfile(wav,dest)
        if role(q)=='narrator':
            result={'samples':rec['samples'],'source_sha256':rec['sha256'],'segments':[],'review_required':False,'emotion':spec['emotion'],'narrator_gender':raw['narrator']['gender']}
        else:
            if key not in aligned:aligned[key]=align_cue(dest,q['text'],mdl,pr,backend,vocab,rev)
            result=copy.deepcopy(aligned[key])
            print('Acoustic alignment',q['id'],result['alignment_mode'],result['phone_count'],result['mean_phone_posterior'],result['warnings'],flush=True)
        result.update(id=q['id'],scene_id=sc['id'],character=q['character'],role=role(q),text=q['text'],file=str(dest.resolve().relative_to(ROOT)),voice=spec['voice'],voice_provider='google',emotion=spec['emotion'],cache_key=key)
        records.append(result)
    al={**source,'cues':records,'voice_provider':'google','voice_model':TTS_MODEL,'provenance':'Google named voices, exact screened PCM, original pinned Hindi acoustic phoneme aligner; narrator off-screen'}
    dump(out/'alignment-preflight.json',al)
    reviews=[q['id'] for q in records if q['review_required']]
    quality={'status':'PASS' if not reviews else 'ALIGNMENT_REVIEW_REQUIRED','requests':requests,'cache_hits':len(work)-len({k for _,_,_,k,h in work if not h}),'unique_cues':len(selected),'screened_cues':progress,'alignment_review':reviews,'voice_model':TTS_MODEL}
    dump(out/'voice-QA.json',quality)
    if reviews:raise RuntimeError('Acoustic alignment needs review: '+', '.join(reviews))
    return al
