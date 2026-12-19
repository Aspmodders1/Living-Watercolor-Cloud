#!/usr/bin/env python3
"""Repair only failed Svara pronunciation-screen cues; keep the same character profile and script."""
import argparse,copy,hashlib,json,shutil,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'voice-production'))
from studio import make_models,accepted,rank
from timing import schedule,RATE
from quality import wav_read,wav_save,master,invoke
from review import assess
from compile_story import compile_story

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--source',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    story_path=ROOT/'v2/story.json';story=compile_story(story_path)
    out=a.output
    if out.exists():raise ValueError('Output must be new')
    shutil.copytree(a.source,out)
    pack=json.loads((out/'voice-pack.json').read_text(encoding='utf-8'))
    if pack['source']!='Svara neural Hindi' or pack['story_source_sha256']!=sha(story_path):raise ValueError('Wrong pack/script')
    records=pack['takes'];failed=[r for r in records if not r['automated_screen_pass']]
    if not failed:raise ValueError('Nothing to repair')
    synth,transcribe=make_models()
    for r in failed:
        cid=r['id'];gender='Female' if r['character']=='meera' else 'Male'
        original=r['text'];style=r['style']
        # Only punctuation/spacing is changed. The original dialogue text in the pack is untouched.
        spaced=original.replace('। ','। ... ',1)
        alternatives=[(spaced,style,.62),(original,'clear',.62)]
        for j,(prompt,tag,temp) in enumerate(alternatives,3):
            tick=time.monotonic();seed=19391+int(cid)*1049+j
            raw=out/'takes'/f'{cid}-{j}-repair-raw.wav';dst=out/'takes'/f'{cid}-{j}-repair.wav'
            try:
                y=synth(prompt,gender,tag,seed,temp);wav_save(raw,y,RATE)
                m=master(raw,dst)
                q={'attempt':j,'seed':seed,'temperature':temp,'file':str(dst.relative_to(out)),'style':tag,'synthesis_text':prompt,**m,'recognition':assess(original,transcribe(dst)),'seconds_to_generate_and_check':round(time.monotonic()-tick,2)}
                r['all_takes'].append(q);print(cid,json.dumps(q,ensure_ascii=False),flush=True)
                if accepted(q):break
            except ValueError as e:print('Rejected repair',cid,j,str(e),flush=True)
        if not any(accepted(q) for q in r['all_takes']) and '।' in original:
            # Separate clauses only for this difficult phrase: same profile and style, a controlled natural pause.
            parts=[x.strip()+'।' for x in original.split('।') if x.strip()]
            if 1<len(parts)<=3:
                j=5;tick=time.monotonic();seed=21107+int(cid)*1049
                raw=out/'takes'/f'{cid}-{j}-repair-raw.wav';dst=out/'takes'/f'{cid}-{j}-repair.wav'
                try:
                    ys=[synth(s,gender,style,seed+i,.55) for i,s in enumerate(parts)]
                    clips=[]
                    for i,y in enumerate(ys):
                        p0=out/'takes'/f'{cid}-{j}-clause{i}-raw.wav';p1=out/'takes'/f'{cid}-{j}-clause{i}.wav'
                        wav_save(p0,y,RATE);master(p0,p1);x,sr=wav_read(p1);clips.append(x)
                    y=np.concatenate([v for i,x in enumerate(clips) for v in ([x] if i==len(clips)-1 else [x,np.zeros(round(.20*RATE),dtype=np.float32)])])
                    wav_save(raw,y,RATE);m=master(raw,dst)
                    q={'attempt':j,'seed':seed,'temperature':.55,'style':style,'file':str(dst.relative_to(out)),'synthesis_text':original,'method':'Separate clauses; same speaker/style, 200ms join pause',**m,'recognition':assess(original,transcribe(dst)),'seconds_to_generate_and_check':round(time.monotonic()-tick,2)}
                    r['all_takes'].append(q);print(cid,json.dumps(q,ensure_ascii=False),flush=True)
                except ValueError as e:print('Rejected clause repair',cid,str(e),flush=True)
        good=[q for q in r['all_takes'] if accepted(q)]
        best=min(good or r['all_takes'],key=rank)
        r['selected_take']=best;r['automated_screen_pass']=accepted(best);r['style']=best.get('style',style)
        src=out/best['file'];dest=out/r['file'];dest.write_bytes(src.read_bytes());r['sha256']=sha(dest)
    waves=[wav_read(out/r['file'])[0] for r in records]
    clock=schedule(story,[len(x) for x in waves]);mix=np.zeros(clock['duration_samples'],dtype=np.float32)
    for q,x,r in zip(clock['cues'],waves,records):
        begin=q['start_sample'];mix[begin:begin+len(x)]=x
        q.update(file=r['file'],sha256=r['sha256'],style=r['style'],automated_screen_pass=r['automated_screen_pass'])
    wav_save(out/'dialogue-only.wav',mix,RATE)
    invoke(['ffmpeg','-y','-loglevel','error','-i',out/'dialogue-only.wav','-c:a','libmp3lame','-b:a','128k',out/'dialogue-studio.mp3'])
    wav_save(out/'dialogue-audition.wav',np.concatenate([v for x in waves for v in (x,np.zeros(round(.40*RATE),dtype=np.float32))]),RATE)
    invoke(['ffmpeg','-y','-loglevel','error','-i',out/'dialogue-audition.wav','-c:a','libmp3lame','-b:a','128k',out/'dialogue-audition.mp3'])
    pack['clock']=clock;pack['takes']=records;pack['automated_screen']='PASS' if all(r['automated_screen_pass'] for r in records) else 'REVIEW_REQUIRED'
    pack['repair']={'original_pack_sha256':sha(a.source/'voice-pack.json'),'cue_ids':[r['id'] for r in failed],'policy':'Original dialogue text, same speaker, changed punctuation/prosody or clear style only; no speech truncation'}
    (out/'voice-pack.json').write_text(json.dumps(pack,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Repair result',pack['automated_screen'],flush=True)
if __name__=='__main__':main()
