"""Explicit mobile launch adapter. No video unless a render mode is selected."""
import argparse,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'cinema-v7'),str(ROOT/'motion-v6'),str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab'),str(ROOT)]
from story import cache_alignment,validate_story,compile_chapter,read_json,dump
from natural_motion import NaturalDirector
from collision import preflight
from render_v7 import render
from screenplay import parse_script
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
        if mode not in ('plan-only','script-cached','script-neural'):raise ValueError('Invalid mode')
        if not script.strip() or len(script.encode())>50000:raise ValueError('Screenplay required (max 50,000 UTF-8 bytes)')
        raw,cat=parse_script(script,width=width);catalog=out/'catalog.json';dump(catalog,cat);dump(out/'story.json',raw)
        if mode=='plan-only':
            shots=[];ledger=Continuity(raw,catalog);previous=None
            for group in validate_story(raw):
                cfg,_=compile_chapter(raw,group,catalog)
                for sc in cfg['scenes']:
                    d=NaturalDirector(sc,[],cfg['characters'],cfg['seed']);preflight(sc,d)
                    ledger.check(sc);camera=CameraTrack(sc,d,hz=16);qa=camera.audit(hz=24)
                    if qa['status']!='PASS':raise ValueError('Camera preflight failed: '+sc['id'])
                    edit=choose(previous,sc);previous=sc
                    shots.append({'id':sc['id'],'duration':sc['duration'],'characters':list(sc['profiles']),'hug_fits':[h.fit_report for h in d.hugs],
                                  'camera':qa,'transition':edit,'sound_event_plan':event_plan(sc,d)})
            dump(out/'continuity-QA.json',ledger.report())
            dump(out/'plan-QA.json',{'status':'PASS','engine':'V7','mode':'plan-only','scenes':shots,'video_rendered':False,'audio_generated':False})
            return
        if mode=='script-neural':
            from speech import generate_alignment
            al=generate_alignment(raw,out/'voices',al)
        else:al=cache_alignment(raw,al)
        dump(out/'alignment.json',al)
    render(raw,catalog,al,out,width,samples)
if __name__=='__main__':main()
