"""One exact PCM clock for off-screen narrator and on-screen characters."""
import hashlib,math,copy
from pathlib import Path
import numpy as np
from pipeline import RATE,schedule as schedule_v7
from quality import wav_read
from storytelling import cues,role,gap,NARRATOR
ROOT=Path(__file__).resolve().parents[1]

def expected(raw):
    return [(q['id'],s['id'],q['character'],q['text']) for s in raw['scenes'] for q in cues(s)]
def validate_alignment(raw,alignment):
    actual=[(q['id'],q['scene_id'],q['character'],q['text']) for q in alignment['cues']]
    if expected(raw)!=actual:raise ValueError('Speech alignment must match every authored cue exactly and in story order')
def rows_qa(rows,n):
    previous=0;switches=0;gaps=[];last=None
    for r in rows:
        a,b=r['start_sample'],r['end_sample']
        if a<previous or b<=a or b>n or b-a!=len(r['wave']):raise ValueError('Overlapping or invalid speech clock')
        if last is not None:
            switches+=role(last)!=role(r);gaps.append(a-previous)
        previous=b;last=r
    return {'status':'PASS','total_samples':n,'speech_cues':len(rows),'narration_cues':sum(role(r)=='narrator' for r in rows),'dialogue_cues':sum(role(r)=='character' for r in rows),
            'speaker_role_switches':switches,'overlap_samples':0,'source_pcm_unchanged':True,'intercue_gaps_ms':[round(v/RATE*1000,3) for v in gaps]}

def schedule(cfg,alignment,blocking,enabled):
    if not enabled:
        rows,n=schedule_v7(cfg,alignment,blocking)
        for s in cfg['scenes']:s['speech_rows']=s['rows']
        return rows,n,rows_qa(rows,n)
    if alignment['clock_hz']!=RATE:raise ValueError('Audio clock mismatch')
    validate_alignment(cfg,alignment);lookup={q['id']:q for q in alignment['cues']};cursor=0;allrows=[]
    fps=cfg['fps'];spf=RATE//fps
    for sc in cfg['scenes']:
        sc['start_sample']=cursor;end=round(.30*RATE);ordered=[];prev=None
        for q in cues(sc):
            c=lookup[q['id']];p=(ROOT/c['file']).resolve()
            if not p.is_relative_to(ROOT) or hashlib.sha256(p.read_bytes()).hexdigest()!=c['source_sha256']:raise ValueError('Missing or changed speech asset')
            x,sr=wav_read(p)
            if sr!=RATE or len(x)!=c['samples'] or not len(x):raise ValueError('Speech sample clock mismatch')
            if role(q)=='character' and not c.get('segments'):raise ValueError('Character requires phoneme alignment')
            if role(q)=='narrator' and c.get('segments'):raise ValueError('Narration must be off-screen, not a phoneme track')
            start=end+(round(gap(prev,q)*RATE) if prev else 0)+round(q.get('pause_before',0.)*RATE);end=start+len(x)
            count=max(7,math.ceil(len(x)/240));xx=np.pad(x,(0,count*240-len(x))).reshape(count,240)
            rms=np.sqrt(np.mean(xx*xx,axis=1));energy=np.clip(np.convolve(rms,np.ones(7)/7,mode='same')/max(.02,float(np.quantile(rms,.9))),0,1)
            r={**c,'start_sample':cursor+start,'end_sample':cursor+end,'local_start':start/RATE,'local_end':end/RATE,
               'gesture':blocking['gestures'].get(q['id'],'question'),'energy':energy,'wave':x,'role':role(q),'emotion':q.get('emotion','calm')}
            ordered.append(r);allrows.append(r);prev=q
        action_end=max((a['to'] for actor in sc['cast'] for a in actor.get('actions',[])),default=0)
        # Source cue durations determine the timeline, not estimated word counts.
        # Explicit pause and action duration remain respected; no speech is clipped.
        required=max(3.,end/RATE+.30+sc.get('tail_pause',0.),action_end+.25)
        frames=math.ceil(required*fps-1e-9);sc['duration']=frames/fps;sc['frames']=frames;sc['samples']=frames*spf
        sc['speech_rows']=ordered;sc['rows']=[r for r in ordered if role(r)=='character'];cursor+=sc['samples']
    if cursor>RATE*90:raise ValueError('Expanded chapter exceeds 90 seconds; split long scenes')
    return allrows,cursor,rows_qa(allrows,cursor)

def proposed(sc,profiles):
    items=[]
    for q in cues(sc):
        a=round(q['at']*RATE);b=round((q['at']+q['max'])*RATE)
        items.append({'id':q['id'],'role':role(q),'speaker':'वाचक' if role(q)=='narrator' else profiles[q['character']]['name'],
                      'text':q['text'],'emotion':q.get('emotion','calm'),'estimated_start_sample':a,'estimated_end_sample':b,'auto_intro':q.get('auto_intro',False),'lip_sync':role(q)=='character'})
    if any(b['estimated_start_sample']<a['estimated_end_sample'] for a,b in zip(items,items[1:])):raise ValueError('Estimated cues overlap')
    return items
