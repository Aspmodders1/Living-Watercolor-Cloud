"""Sample-clock Hindi dialogue and visemes. Reuse acoustic tracks only by exact audio hash.
Unmatched voices use transcript-derived phones and measured audio activity: approximate timing.
"""
from pathlib import Path
import json,hashlib,wave,bisect,math,unicodedata
import numpy as np
RATE=24000
SHAPES={'REST':(.046,.002,0,0),'MBP':(.052,.001,0,0),'FV':(.056,.020,.85,0),'AA':(.065,.069,.18,.22),'AH':(.053,.039,.18,.10),'EE':(.071,.025,.65,.02),'EH':(.066,.043,.50,.18),'OH':(.043,.057,.09,.10),'OO':(.030,.041,.04,0),'AI':(.066,.052,.25,.18),'AU':(.043,.052,.10,.12),'TDN':(.059,.023,.65,.60),'RETRO':(.052,.026,.45,.18),'SZ':(.064,.020,.85,.01),'SH':(.044,.033,.54,0),'KG':(.052,.036,.18,.07),'L':(.061,.030,.52,.65),'R':(.055,.031,.3,.22),'Y':(.063,.025,.5,.10),'H':(.055,.043,.2,.10)}
GROUPS={'MBP':'p pʰ b bʰ bʱ m ⁿm','FV':'f v ʋ','AA':'ɑː ɑ aː a','AH':'ə ɐ ʌ','EE':'i iː ɪ ɨ','EH':'e eː ɛ ɛː','OH':'o oː ɔ ɔː','OO':'u uː ʊ w','AI':'aːi ai əi','AU':'aːu au əu','TDN':'t̪ t̪ʰ d̪ d̪ʰ d̪ʱ t d tʰ dʰ n ⁿ','RETRO':'ʈ ʈʰ ɖ ɖʰ ɖʱ ɳ ɽ ɽʱ ɽʰ','SZ':'s z','SH':'ɕ ʂ ʃ ʒ c cʰ ɟ ɟʰ tʃ dʒ kʃ ɲ','KG':'k kʰ g gʰ ɡ ɡʰ q ŋ x ɣ gj','L':'l l̩ l̩ː','R':'r ɾ ɹ ɹ̩ ɹ̩ː','Y':'j','H':'h ɦ ʔ'}
IPA={p:k for k,v in GROUPS.items() for p in v.split()}
DEV_C={**dict.fromkeys('पफबभम','MBP'),**dict.fromkeys('वफ़','FV'),**dict.fromkeys('तथदधन','TDN'),**dict.fromkeys('टठडढणड़ढ़','RETRO'),**dict.fromkeys('सज़','SZ'),**dict.fromkeys('चछजझशषञ','SH'),**dict.fromkeys('कखगघङक़ख़ग़','KG'),'ल':'L','र':'R','य':'Y','ह':'H'}
DEV_V={'अ':'AH','आ':'AA','इ':'EE','ई':'EE','उ':'OO','ऊ':'OO','ए':'EH','ऐ':'AI','ओ':'OH','औ':'AU','ऋ':'R','ा':'AA','ि':'EE','ी':'EE','ु':'OO','ू':'OO','े':'EH','ै':'AI','ो':'OH','ौ':'AU','ृ':'R','ॉ':'OH','ॅ':'EH'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pcm(p):
    with wave.open(str(p),'rb') as f:
        if f.getframerate()!=RATE or f.getnchannels()!=1 or f.getsampwidth()!=2:raise ValueError('Voice format must be mono 24kHz PCM16')
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(np.float32)/32768
def hint_phones(text):
    result=[]
    for word in text.split():
        chars=list(unicodedata.normalize('NFC',word))
        for i,ch in enumerate(chars):
            nxt=chars[i+1] if i+1<len(chars) else ''
            if ch in DEV_C:
                result.append(DEV_C[ch])
                if nxt in DEV_V:continue
                if nxt=='्' or not nxt or nxt in '।!?.,':continue
                result.append('AH')
            elif ch in DEV_V:result.append(DEV_V[ch])
            elif ch in 'ंँ':result.append('TDN')
        result.append('REST')
    return result or ['AH']
def approximate(text,samples):
    # Audio activity at 10ms, real pauses are preserved. Text gives likely articulation,
    # never a claim of machine-measured phoneme boundaries.
    hop=240;count=math.ceil(len(samples)/hop)
    energy=np.array([math.sqrt(float(np.mean(samples[i*hop:min(len(samples),(i+1)*hop)]**2))) for i in range(count)])
    gate=max(.0028,float(np.percentile(energy,80))*.045)
    active=energy>gate
    # smooth short holes, retain >=40ms silences
    for i in range(1,count-1):
        if active[max(0,i-2):min(count,i+3)].sum()>=3:active[i]=True
    ph=[p for p in hint_phones(text) if p!='REST'];weights=np.array([1.4 if p in ('AA','EE','EH','OH','OO','AI','AU') else .8 for p in ph]);bounds=np.cumsum(weights)/sum(weights)
    nactive=max(1,int(active.sum()));idx=0;out=[]
    for i,isvoice in enumerate(active):
        if isvoice:
            pos=(idx+.5)/nactive;k=min(len(ph)-1,int(np.searchsorted(bounds,pos)));v=ph[k];idx+=1
        else:v='REST'
        start=i*hop;end=min(len(samples),(i+1)*hop)
        if out and out[-1]['viseme']==v:out[-1]['end_sample']=end
        else:out.append({'start_sample':start,'end_sample':end,'viseme':v})
    return out
def prepare(pack,alignment):
    pack=Path(pack);m=json.loads((pack/'voice-pack.json').read_text());known={}
    if alignment and Path(alignment).exists():
        for c in json.loads(Path(alignment).read_text())['cues']:known[c['sha256']]=c
    tracks=[]
    for c in m['clock']['cues']:
        path=pack/c['file'];actual=sha(path)
        if actual!=c['sha256']:raise ValueError('Voice hash mismatch '+c['id'])
        samples=pcm(path)
        if len(samples)!=c['length_samples']:raise ValueError('Sample clock mismatch '+c['id'])
        a=known.get(actual)
        if a and a['samples']==len(samples):
            seg=[{'start_sample':s['start_sample'],'end_sample':s['end_sample'],'viseme':IPA.get(s['phone'],'REST' if s['phone']=='REST' else 'AH')} for s in a['segments']]
            source='cached-acoustic-CTC'
        else:seg=approximate(c['text'],samples);source='transcript+measured-audio-activity'
        assert seg[0]['start_sample']==0 and seg[-1]['end_sample']==len(samples)
        assert all(x['end_sample']==y['start_sample'] for x,y in zip(seg,seg[1:]))
        tracks.append({**c,'source':source,'segments':seg})
    return {'sample_rate':RATE,'duration_samples':m['clock']['duration_samples'],'cues':tracks}
class Clock:
    def __init__(self,track):
        self.track=track
        for c in track['cues']:c['ends']=[s['end_sample'] for s in c['segments']]
    def at(self,t):
        n=round(t*RATE)
        for c in self.track['cues']:
            p=n-c['start_sample']
            if 0<=p<c['length_samples']:
                seg=c['segments'];i=bisect.bisect_right(c['ends'],p);s=seg[i];a=SHAPES[s['viseme']]
                # 26ms coarticulation at phone boundaries.
                if i and p-s['start_sample']<624:
                    r=min(624,max(1,(s['end_sample']-s['start_sample'])//2));mix=min(1,(p-s['start_sample'])/r);mix=.5+.5*mix*mix*(3-2*mix);b=SHAPES[seg[i-1]['viseme']];a=tuple(v*mix+w*(1-mix) for v,w in zip(a,b))
                if i+1<len(seg) and s['end_sample']-p<624:
                    r=min(624,max(1,(s['end_sample']-s['start_sample'])//2));mix=min(1,(s['end_sample']-p)/r);mix=.5+.5*mix*mix*(3-2*mix);b=SHAPES[seg[i+1]['viseme']];a=tuple(v*mix+w*(1-mix) for v,w in zip(a,b))
                return c['character'],a,c['text'],s['viseme']
        return None,None,None,'REST'
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--pack',default='voice-assets/lost-lantern');p.add_argument('--alignment',default='character-engine/demo-alignment.json');p.add_argument('--out',required=True);a=p.parse_args();track=prepare(a.pack,a.alignment);Path(a.out).write_text(json.dumps(track,ensure_ascii=False,indent=2));print('Acoustic cached:',sum(c['source']=='cached-acoustic-CTC' for c in track['cues']),'/',len(track['cues']))
