"""V9 end-to-end: actual Google PCM -> Hindi acoustic phones -> V8 cinema renderer.
No silent switches or guessed timing. Video path is named V9, renderer stays V8.
"""
import argparse,os,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'production-v9')]
from google_provider import parse_google_script,generate_alignment
from storytelling import validate_story,role
from speech_clock import schedule
from story import compile_chapter,dump,read_json
import render_v8
from render_v8 import render
from PIL import Image
from scene_bridge import SpeakerTimeline
from natural_motion import NaturalDirector
from collision import preflight
from framing import CameraTrack
from visemes import SHAPES
from pipeline import RATE
import numpy as np
def actual_lip_qa(raw,catalog,alignment,out):
    counts={'actor_samples_during_narration':0,'mouth_mismatches':0,'dialogue_active_samples':0,'visible_speaker_nonrest_samples':0,'narration_samples':0}
    scenes=[];all_phones=[]
    for group in validate_story(raw):
        ids={s['id'] for s in group};cfg,b=compile_chapter(raw,group,catalog)
        rows,n,clock=schedule(cfg,{**alignment,'cues':[q for q in alignment['cues'] if q['scene_id'] in ids]},b,True)
        tl=SpeakerTimeline([r for r in rows if role(r)=='character'])
        for r in rows:
            if role(r)=='narrator':
                assert not r['segments'];continue
            seg=r['segments'];assert seg[0]['start_sample']==0 and seg[-1]['end_sample']==len(r['wave']) and all(x['end_sample']==y['start_sample'] for x,y in zip(seg,seg[1:]))
            all_phones.append({'id':r['id'],'phone_count':r['phone_count'],'mean_phone_posterior':r['mean_phone_posterior'],'mode':r['alignment_mode'],'review_required':r['review_required'],'clock_hz':RATE})
        for sc in cfg['scenes']:
            d=NaturalDirector(sc,sc['rows'],cfg['characters'],cfg['seed']);preflight(sc,d,hz=30,timeline=tl)
            cam=CameraTrack(sc,d,tl,hz=16).audit(hz=30)
            hug=[h.fit_report for h in d.hugs];scenes.append({'id':sc['id'],'duration':sc['duration'],'camera':cam,'hug':hug,'speech_clock':clock})
            if cam['status']!='PASS':raise RuntimeError('Camera preflight failed')
            for j in range(round(sc['duration']*120)):
                t=(j+.5)/120;sample=sc['start_sample']+round(t*RATE)
                active=next((r for r in sc['speech_rows'] if r['start_sample']<=sample<r['end_sample']),None)
                states=d.scene_states(t,sample,tl)
                if active:
                    counts['narration_samples' if role(active)=='narrator' else 'dialogue_active_samples']+=1
                for cid,s in states.items():
                    if active and role(active)=='narrator':counts['actor_samples_during_narration']+=1
                    _,v,m=tl.sample(cid,sample)
                    if s['viseme']!=v or not np.array_equal(s['mouth'],m):counts['mouth_mismatches']+=1
                    if not active or cid!=active['character']:
                        if s['viseme']!='REST' or not np.array_equal(s['mouth'],SHAPES['REST']):counts['mouth_mismatches']+=1
                    elif s['viseme']!='REST':counts['visible_speaker_nonrest_samples']+=1
    passed=counts['mouth_mismatches']==0 and counts['visible_speaker_nonrest_samples']>0 and all(not r['review_required'] for r in all_phones) and bool(all_phones)
    rep={'status':'PASS' if passed else 'FAIL','source':'Actual Google TTS WAVs, pinned Hindi acoustic alignment, exact PCM/viseme clock','pose_sample_hz':120,'counts':counts,'phonemes':all_phones,'scenes':scenes,'human_visual_review_required':True}
    dump(out/'V9-lip-sync-QA.json',rep)
    print('V9 LIP QA',json.dumps({'status':rep['status'],'counts':counts,'phonemes':all_phones},ensure_ascii=False),flush=True)
    if not passed:raise RuntimeError('Actual Google lip-sync QA failed')
    return rep
def scene_lighting(im,sc,t):
    # Grade the complete stage, including actors, so lighting matches the story.
    # No timed geometry changes or resampling; lip-sync and identity stay intact.
    when=sc.get('time_of_day','day')
    if when=='day':return _original_lighting(im,sc,t)
    a=np.asarray(im,dtype=np.float32)
    h,w=a.shape[:2];yy,xx=np.mgrid[0:h,0:w]
    if when=='night':
        light=np.clip(1-.22*((xx/w-.62)**2+(yy/h-.43)**2),.72,1.)[:,:,None]
        graded=a*np.array([.51,.65,.82],dtype=np.float32)[None,None,:]*light+np.array([7.,12.,24.])
    elif when=='morning':
        light=np.clip(.94+.10*(1-yy/h),.94,1.04)[:,:,None]
        graded=a*np.array([1.05,1.015,.94],dtype=np.float32)[None,None,:]*light+np.array([6.,3.,0.])
    else:
        graded=a*np.array([.94,.78,.67],dtype=np.float32)[None,None,:]+np.array([15.,8.,5.])
    im.paste(Image.fromarray(np.uint8(np.clip(graded,0,255))))
_original_lighting=render_v8.lighting

def produce(raw,catalog,out,width,samples,max_new=8,alignment_only=False):
    out.mkdir(parents=True,exist_ok=True)
    source=read_json(ROOT/'character-engine/demo-alignment.json')
    alignment=generate_alignment(raw,out/'voices',source,max_new=max_new)
    dump(out/'alignment.json',alignment)
    actual_lip_qa(raw,catalog,alignment,out)
    if alignment_only:return
    render_v8.lighting=scene_lighting
    try:render(raw,catalog,alignment,out,width,samples)
    finally:render_v8.lighting=_original_lighting
    target=out/'Living-Watercolor-Studio-V9.mp4';(out/'Living-Watercolor-Studio-V8.mp4').replace(target)
    report=read_json(out/'studio-QA.json');report.update(engine='V9',voice_provider='google',voice_model=alignment['voice_model'],google_cast=raw['google_cast'],lip_sync_QA='PASS',renderer='V8 cinema core',scene_lighting=[{'scene':s['id'],'time_of_day':s.get('time_of_day','day')} for s in raw['scenes']])
    dump(out/'studio-QA.json',report)
    print('V9 RENDER COMPLETE',target,report['duration_s'],report['status'],flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--script',type=Path,default=ROOT/'production-v9/demo-script.txt');p.add_argument('--out',type=Path,required=True);p.add_argument('--width',type=int,choices=(360,540,720),default=360);p.add_argument('--samples',type=int,choices=(1,2),default=1);p.add_argument('--max-new',type=int,default=4);p.add_argument('--alignment-only',action='store_true');a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True);raw,cat=parse_google_script(a.script.read_text(),width=a.width);catalog=a.out/'catalog.json';dump(catalog,cat);dump(a.out/'story.json',raw)
    produce(raw,catalog,a.out,a.width,a.samples,a.max_new,a.alignment_only)
if __name__=='__main__':main()
