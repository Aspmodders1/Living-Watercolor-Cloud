#!/usr/bin/env python3
"""Hindi acoustic phoneme timing with optional script-constrained CTC alignment.
A neural timing estimate, not human annotated boundaries. No metronomic fallback.
"""
import argparse, hashlib, json, math, sys, unicodedata
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'voice-lab'))
from quality import wav_read
RATE=24000
MODEL='xnpx/wav2vec2-large-xlsr-ipa-phonemes'
# Verified public Hindi IPA model; exact revision resolved at run and recorded.

def runs(values):
    a=np.asarray(values)
    if len(a)==0:return []
    cuts=np.r_[0,np.flatnonzero(a[1:]!=a[:-1])+1,len(a)]
    return [(int(s),int(e),a[s]) for s,e in zip(cuts[:-1],cuts[1:])]

def greedy(logp,blank):
    return [{'token_id':int(k),'start_frame':s,'end_frame':e,'confidence':round(float(np.exp(logp[s:e,int(k)]).mean()),4)} for s,e,k in runs(logp.argmax(axis=1)) if int(k)!=blank]

def forced_ctc(logp,target,blank):
    """Viterbi over blank/label states. Handles repeated labels correctly."""
    T,V=logp.shape
    if not target or len(target)>T:raise ValueError('Invalid CTC target length')
    labels=np.full(2*len(target)+1,blank,dtype=int);labels[1::2]=target;S=len(labels)
    prev=np.full(S,-np.inf);prev[0]=logp[0,blank];prev[1]=logp[0,labels[1]]
    back=np.zeros((T,S),dtype=np.int8)
    skip=np.zeros(S,dtype=bool);skip[2:]=(labels[2:]!=blank)&(labels[2:]!=labels[:-2])
    for t in range(1,T):
        one=np.r_[-np.inf,prev[:-1]];two=np.r_[-np.inf,-np.inf,prev[:-2]]
        two[~skip]=-np.inf
        opts=np.stack([prev,one,two]);choice=opts.argmax(axis=0)
        prev=np.max(opts,axis=0)+logp[t,labels];back[t]=choice
    s=S-1 if prev[-1]>prev[-2] else S-2;score=float(prev[s])
    if not np.isfinite(score):raise ValueError('No valid CTC alignment')
    states=np.zeros(T,dtype=int)
    for t in range(T-1,-1,-1):
        states[t]=s
        if t:s-=int(back[t,s])
    out=[]
    for i,k in enumerate(target):
        ids=np.flatnonzero(states==2*i+1)
        if not len(ids):raise ValueError('Missing aligned target phoneme')
        a,b=int(ids[0]),int(ids[-1])+1
        out.append({'token_id':int(k),'start_frame':a,'end_frame':b,'confidence':round(float(np.exp(logp[a:b,k]).mean()),4)})
    penalty=float((logp.max(axis=1).sum()-score)/T)
    return out,round(penalty,4)

def edit_rate(a,b):
    if not a:return None
    d=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        n=[i]
        for j,y in enumerate(b,1):n.append(min(n[-1]+1,d[j]+1,d[j-1]+int(x!=y)))
        d=n
    return d[-1]/len(a)

# eSpeak Hindi and the IPA checkpoint use different transcription conventions.
# Prefer the known checkpoint convention, but never silently invent unknown phones.
ALIASES={'ʌ':'ə','aː':'ɑː','a':'ə','ɐ':'ə','ɪ':'i','i':'iː','ʊ':'u','u':'uː',
'e':'eː','o':'oː','ɛ':'aːi','ɛː':'aːi','ɔ':'aːu','ɔː':'aːu','əi':'aːi','əu':'aːu','ai':'aːi','au':'aːu',
'ɡ':'g','ɡʰ':'gʰ','ɡʱ':'gʰ','bʱ':'bʰ','dʱ':'d̪ʰ','d̪ʱ':'d̪ʰ','ɖʱ':'ɖʰ','d':'d̪','t':'t̪','tʰ':'t̪ʰ','dʰ':'d̪ʰ',
'tʃ':'c','tʃʰ':'cʰ','tɕ':'c','tɕʰ':'cʰ','dʒ':'ɟ','dʒʰ':'ɟʰ','dʒʱ':'ɟʰ','dʑ':'ɟ','ʃ':'ɕ','ʒ':'z','ʋ':'v','w':'v','ɹ':'r',
'ɾ':'r','r.':'ɽ','ʔ':'h','kː':'k','ɡː':'g','tː':'t̪','dː':'d̪'}
# Only genuine phone-convention alternatives: vowel length, rhotic and glottal voicing.
EQUIV=[{'i','iː'},{'u','uː'},{'r','ɾ'},{'h','ɦ'},{'oː','aːu'},{'eː','aːi'}]
def norm(x):
    return unicodedata.normalize('NFC',x).replace('ˈ','').replace('ˌ','').replace('͡','').replace('͜','')
def equiv(p,q):
    return p==q or any(p in g and q in g for g in EQUIV)

def canonical_expected(ipa,vocab):
    out=[];unknown=[];n=0; mapped_sources=0
    for raw in ipa.strip().split():
        if raw=='|':continue
        n+=1
        # NFD is needed for precomposed ũ/ẽ in eSpeak output.
        d=unicodedata.normalize('NFD',raw);nasal='̃' in d
        raw=norm(d.replace('̃',''))
        found=next((x for x in (ALIASES.get(raw,raw),raw) if x in vocab and x not in ('<pad>','<unk>','|')),None)
        if found is None:unknown.append(raw);continue
        out.append(found)
        if nasal and 'ⁿ' in vocab:out.append('ⁿ')
        elif nasal:unknown.append(raw+'̃');continue
        mapped_sources+=1
    return {'ipa':ipa,'expected':out,'unmapped':unknown,'coverage':round(mapped_sources/max(n,1),4)}

def pronunciation(text,vocab,backend):
    from phonemizer.separator import Separator
    ipa=backend.phonemize([text],separator=Separator(phone=' ',word=' | '),strip=True)[0]
    return canonical_expected(ipa,vocab)

def adapt_conventions(expected,observed):
    """Only adapt genuine near-equivalent conventions using monotonic edit alignment.
    Do not insert an observed extra schwa or substitute arbitrary phones.
    """
    n,m=len(expected),len(observed)
    d=np.zeros((n+1,m+1));d[:,0]=np.arange(n+1);d[0,:]=np.arange(m+1)
    back=np.zeros((n+1,m+1),dtype=np.int8)
    back[1:,0]=1;back[0,1:]=2
    for i in range(1,n+1):
        for j in range(1,m+1):
            match=0 if expected[i-1]==observed[j-1] else .15 if equiv(expected[i-1],observed[j-1]) else 1
            cand=(d[i-1,j-1]+match,d[i-1,j]+1,d[i,j-1]+1)
            k=int(np.argmin(cand));d[i,j]=cand[k];back[i,j]=k
    adapted=list(expected);i,j=n,m;changes=[]
    while i or j:
        k=back[i,j]
        if i and j and k==0:
            if expected[i-1]!=observed[j-1] and equiv(expected[i-1],observed[j-1]):
                adapted[i-1]=observed[j-1];changes.append({'index':i-1,'expected':expected[i-1],'accepted_variant':observed[j-1]})
            i-=1;j-=1
        elif i and (k==1 or not j):i-=1
        else:j-=1
    return adapted,changes,round(float(d[n,m])/max(n,1),4)

def quiet_intervals(wav,rate=RATE,min_ms=130):
    k=rate//100;n=len(wav)//k
    if not n:return []
    rms=np.sqrt(np.mean(wav[:n*k].reshape(n,k)**2,axis=1));db=20*np.log10(np.maximum(rms,1e-8))
    threshold=max(-52.,float(np.percentile(db,90))-32)
    # Real low-energy gaps (not CTC blanks, which often occur inside phonemes).
    q=db<threshold
    spans=[]
    for a,b,v in runs(q):
        if not v:continue
        if b-a>=math.ceil(min_ms/10) or a==0 or b==n:
            lo=a*k;hi=b*k if b<n else len(wav)
            # Stop closure/grace around internal silence prevents chattering.
            if a>0:lo+=round(.025*rate)
            if b<n:hi-=round(.025*rate)
            if hi-lo>=round(.04*rate):spans.append((lo,hi))
    return spans

def conv_geometry(config):
    stride=1;rf=1
    for k,s in zip(config.conv_kernel,config.conv_stride):
        rf+=(int(k)-1)*stride;stride*=int(s)
    return stride,rf

def timed_phones(phone_runs,id_to_token,blank,nsamples,stride,rf,audio):
    """Preliminary boundaries from emission centres; preserve actual pause intervals."""
    seq=[]
    for r in phone_runs:
        p=id_to_token.get(r['token_id'],'<unk>')
        if p in ('|','<pad>','<unk>','<s>','</s>') or r['token_id']==blank:continue
        # Map conv receptive-field center back to original 24 kHz sample clock.
        center=(rf/2+(r['start_frame']+r['end_frame']-1)*stride/2)*RATE/16000
        center=int(np.clip(round(center),0,nsamples-1))
        seq.append({**r,'phone':p,'center_sample':center})
    if not seq:raise ValueError('No recognised phonemes')
    for i,r in enumerate(seq):
        if i and r['center_sample']<=seq[i-1]['center_sample']:raise ValueError('Non-monotonic centers')
    quiet=quiet_intervals(audio)
    centers=[r['center_sample'] for r in seq]
    # First/last phone can extend into non-quiet onset/offset by a small margin.
    start=max(0,centers[0]-round(.07*RATE));end=min(nsamples,centers[-1]+round(.09*RATE))
    for a,b in quiet:
        if a==0 and b<=centers[0]:start=max(start,b)
        if b==nsamples and a>=centers[-1]:end=min(end,a)
    boundaries=[start]+[(a+b)//2 for a,b in zip(centers,centers[1:])]+[end]
    out=[]
    for i,r in enumerate(seq):
        a,b=boundaries[i],boundaries[i+1];c=r['center_sample']
        # A low-energy gap not containing phoneme evidence is always rest.
        for u,v in quiet:
            if c<u and a<u<b:b=u
            elif c>=v and a<v<b:a=v
        if a<=c<b:
            out.append({**r,'start_sample':int(a),'end_sample':int(b)})
        else:raise ValueError('Phoneme evidence excluded by pause segmentation')
    full=[];cursor=0
    for r in out:
        if r['start_sample']<cursor:raise ValueError('Overlap')
        if r['start_sample']>cursor:full.append({'phone':'REST','start_sample':cursor,'end_sample':r['start_sample'],'confidence':None})
        full.append(r);cursor=r['end_sample']
    if cursor<nsamples:full.append({'phone':'REST','start_sample':cursor,'end_sample':nsamples,'confidence':None})
    return full,quiet

def align_cue(path,text,model,processor,backend,vocab,revision):
    import torch
    x,sr=wav_read(path)
    if sr!=RATE:raise ValueError('Only exact PCM 24kHz audio allowed')
    y=resample_poly(x,2,3).astype(np.float32)
    feed=processor(y,sampling_rate=16000,return_tensors='pt')
    with torch.inference_mode():logp=model(**{k:v for k,v in feed.items() if k in ('input_values','attention_mask')}).logits[0].log_softmax(-1).cpu().numpy()
    blank=int(model.config.pad_token_id);inv={int(i):k for k,i in vocab.items() if i<logp.shape[-1]}
    if blank not in inv:raise ValueError('Invalid blank ID')
    obs=greedy(logp,blank)
    ignore={blank,vocab.get('|',-1),vocab.get('<unk>',-1)}
    detected=[r['token_id'] for r in obs if r['token_id'] not in ignore]
    expected=pronunciation(text,vocab,backend);observed=[inv.get(i,'<unk>') for i in detected]
    adapted,changes,weighted=adapt_conventions(expected['expected'],observed)
    target=[vocab[p] for p in adapted]
    per=edit_rate(target,detected);mode='acoustic-recognition';pathrows=obs;penalty=None;warn=[];forced_stats=None
    if expected['coverage']>=.92 and per is not None and per<=.45 and target:
        try:
            candidate,penalty=forced_ctc(logp,target,blank)
            # Avoid forcing an incorrect script onto the speech. Low evidence stays review-required.
            values=np.array([r['confidence'] for r in candidate]);mean=float(values.mean())
            forced_stats={'mean_posterior':round(mean,4),'p10_posterior':round(float(np.percentile(values,10)),4),'low_evidence_fraction':round(float((values<.1).mean()),4)}
            if penalty<=1.25 and mean>=.35 and forced_stats['low_evidence_fraction']<=.30:
                pathrows=candidate;mode='script-constrained-acoustic-ctc'
            else:warn.append('Script-constrained path weak; using recognised acoustic phones')
        except ValueError as e:warn.append(str(e))
    else:warn.append('Expected IPA and recognition differ; using acoustic phones')
    stride,rf=conv_geometry(model.config)
    segments,quiet=timed_phones(pathrows,inv,blank,len(x),stride,rf,x)
    phones=[r for r in segments if r['phone']!='REST'];conf=float(np.mean([r['confidence'] for r in phones]))
    if len(phones)<3:warn.append('Too few acoustic phones')
    if conf<.40:warn.append('Low average phone evidence')
    if mode=='script-constrained-acoustic-ctc' and forced_stats['low_evidence_fraction']>.10:warn.append('Some constrained phonemes have weak acoustic evidence')
    if per is None or per>.45:warn.append('High script/recognition phone disagreement')
    return {'sample_rate':RATE,'samples':len(x),'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'alignment_mode':mode,'neural_frame_step_ms':stride/16,'receptive_field_ms':rf/16,
        'recognised_ipa':[inv.get(i,'<unk>') for i in detected],'expected_pronunciation':expected,'script_phone_disagreement':round(per,4) if per is not None else None,'forced_path_penalty':penalty,'forced_candidate_stats':forced_stats,'model_convention_target':adapted,'accepted_convention_variants':changes,'weighted_phone_disagreement':weighted,'mean_phone_posterior':round(conf,4),'phone_count':len(phones),'quiet_intervals':[list(x) for x in quiet],'segments':segments,'review_required':bool(warn),'warnings':warn,'alignment_ground_truth_verified':False}

def main():
    p=argparse.ArgumentParser();p.add_argument('--demo',type=Path,default=ROOT/'lip-sync/demo.json');p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    import torch
    from transformers import Wav2Vec2Processor,Wav2Vec2ForCTC
    from huggingface_hub import HfApi
    from phonemizer.backend import EspeakBackend
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    rev=HfApi().model_info(MODEL).sha
    pr=Wav2Vec2Processor.from_pretrained(MODEL,revision=rev)
    m=Wav2Vec2ForCTC.from_pretrained(MODEL,revision=rev).eval()
    vocab=pr.tokenizer.get_vocab();backend=EspeakBackend('hi',preserve_punctuation=False,with_stress=False)
    cfg=json.loads(a.demo.read_text());results=[]
    for c in cfg['cues']:
        path=ROOT/c['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==c['sha256']
        q=align_cue(path,c['text'],m,pr,backend,vocab,rev)
        results.append({**c,**q});print(c['id'],q['alignment_mode'],q['phone_count'],q['script_phone_disagreement'],q['mean_phone_posterior'],q['warnings'],flush=True)
        (a.out/'phoneme-progress.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    (a.out/'phonemes.json').write_text(json.dumps({'model':MODEL,'model_revision':rev,'phoneme_inventory':list(vocab),'clock_hz':RATE,'cues':results},ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
