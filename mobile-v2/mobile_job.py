"""Explicit mobile launch adapter. No video unless a render mode is selected."""
import argparse,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'production-v9'),str(ROOT/'storytelling-v8'),str(ROOT/'cinema-v7'),str(ROOT/'motion-v6'),str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab'),str(ROOT)]
from story import compile_chapter,read_json,dump
from storytelling import parse_script,validate_story
from speech_clock import proposed
from voice_v8 import cache_alignment
from google_provider import parse_google_script,plan as google_plan
from natural_motion import NaturalDirector
from collision import preflight
from render_v8 import render
from continuity import Continuity
from framing import CameraTrack
from transitions import choose
from soundstage import event_plan
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out;out.mkdir(parents=True,exist_ok=True)
    mode=os.environ.get('LWC_MODE','plan-only');script=os.environ.get('LWC_SCRIPT','');width=int(os.environ.get('LWC_WIDTH','540'));samples=int(os.environ.get('LWC_SAMPLES','1'))
    assert width in (360,540,720) and samples in (1,2)
    if mode=='motion-qa':
        from qa_motion import audit,demo_scenes,pair_matrix,still_sheet
        demos=demo_scenes();q=audit(demos);q['pair_matrix']=pair_matrix();dump(out/'V6-motion-QA.json',q);still_sheet(demos,out)
        if q['status']!='PASS':raise RuntimeError('Motion QA failed')
        return
    al=read_json(ROOT/'character-engine/demo-alignment.json')
    if mode=='render-demo':
        raw=read_json(ROOT/'studio/demo-story.json');catalog=ROOT/'character-engine/demo-catalog.json'
    else:
        if mode not in ('plan-only','script-cached','script-neural','script-google'):raise ValueError('Invalid mode')
        if not script.strip() or len(script.encode())>50000:raise ValueError('Screenplay required (max 50,000 UTF-8 bytes)')
        raw,cat=(parse_google_script if mode in ('plan-only','script-google') else parse_script)(script,width=width);catalog=out/'catalog.json';dump(catalog,cat);dump(out/'story.json',raw)
        if mode=='plan-only':
            shots=[];ledger=Continuity(raw,catalog);previous=None
            for group in validate_story(raw):
                cfg,_=compile_chapter(raw,group,catalog)
                for sc in cfg['scenes']:
                    d=NaturalDirector(sc,[],cfg['characters'],cfg['seed']);preflight(sc,d)
                    ledger.check(sc);camera=CameraTrack(sc,d,hz=16);qa=camera.audit(hz=24)
                    if qa['status']!='PASS':raise ValueError('Camera preflight failed: '+sc['id'])
                    speech=proposed(sc,sc['profiles'])
                    for item,q in zip(speech, __import__('storytelling').cues(sc)):item['google_voice']=raw['google_cast'][q['character']]
                    edit=choose(previous,{**sc,'rows':[{'local_start':x['estimated_start_sample']/24000} for x in speech]});previous=sc
                    shots.append({'id':sc['id'],'duration':sc['duration'],'characters':list(sc['profiles']),'hug_fits':[h.fit_report for h in d.hugs],
                                  'camera':qa,'transition':edit,'sound_event_plan':event_plan(sc,d),'speech_plan':speech})
            dump(out/'continuity-QA.json',ledger.report())
            known=google_plan(raw,ROOT/'.lwc-google-cache');dump(out/'plan-QA.json',{'status':'PASS','engine':'V9','google_cast':raw['google_cast'],'estimated_uncached_unique_cues':len({k for _,_,_,k,h in known if not h}),'api_request_cap':8,'narrator':raw.get('narrator',{'mode':'off'}),'timing':'estimated; render uses actual PCM sample lengths','mode':'plan-only','scenes':shots,'video_rendered':False,'audio_generated':False})
            return
        if mode=='script-google':
            from render_google import produce
            produce(raw,catalog,out,width,samples,max_new=8)
            return
        if mode=='script-neural':
            from voice_v8 import generate_alignment
            al=generate_alignment(raw,out/'voices',al)
        else:al=cache_alignment(raw,al)
        dump(out/'alignment.json',al)
    render(raw,catalog,al,out,width,samples)
if __name__=='__main__':main()
