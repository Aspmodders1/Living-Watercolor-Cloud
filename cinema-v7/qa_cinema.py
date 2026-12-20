"""No-video production preflight: real V6 poses, actual cached PCM in-memory, stills only."""
import argparse,json,math,sys,tempfile,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'motion-v6'),str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab'),str(ROOT)]
from continuity import Continuity,setting_seed
from framing import CameraTrack
from transitions import choose,blend
from soundstage import mix
from qa_motion import demo_scenes
from render_v7 import render_frame
from story import read_json,dump,compile_chapter,validate_story
from screenplay import parse_script
from visual import background
from story_render import field_noise
from natural_motion import NaturalDirector
from pipeline import RATE
from PIL import Image,ImageDraw
import numpy as np

def run(out):
    raw=read_json(ROOT/'studio/demo-story.json');ledger=Continuity(raw,ROOT/'character-engine/demo-catalog.json')
    demos=demo_scenes();cams=[];sound=[];edits=[];prev=None;tracks=[];stills=[]
    for sc,d,tl,seed in demos:
        shot=ledger.check(sc);cam=CameraTrack(sc,d,tl);tracks.append(cam)
        ca=cam.audit();cams.append({'scene':sc['id'],**ca})
        ed=choose(prev,sc);edits.append({'scene':sc['id'],**ed});prev=sc
        start=sc['start_sample'];n=sc['samples']
        rows=[{**r,'start_sample':r['start_sample']-start,'end_sample':r['end_sample']-start} for r in sc['rows']]
        _,q=mix({'scenes':[{**sc,'start_sample':0}],'seed':seed},rows,n,[d])
        sound.append({'scene':sc['id'],**q})
        # Actual stills through the V7 renderer (same function used in video generation).
        grain=field_noise(360,640,seed);bg=background((360,640),sc,shot['setting_seed'])
        for t in ([1.0,5.0] if sc['id']=='adults' else [min(2.1,sc['duration']/2)]):
            im,_,_,mode,err=render_frame(sc,{'seed':seed},d,t,start+round(t*RATE),bg,grain,tl,cam)
            stills.append((im,f"{sc['id']} · {mode}"))
    # Two same-location shots with opposite dialogue order and case/Unicode normalization.
    script='स्थान: बगीचा\nNia: नमस्ते!\nआरव: आज कैसा दिन है?\nस्थान: बगीचा\nआरव: बहुत अच्छा।\nＮＩＡ: चलो।'
    a,c=parse_script(script);cids=[[x['character'] for x in s['cast']] for s in a['scenes']]
    assert len(set(cids[0]+cids[1]))==2
    with tempfile.TemporaryDirectory() as tmp:
        cat=Path(tmp)/'catalog.json';dump(cat,c);l=Continuity(a,cat)
        cfg,_=compile_chapter(a,a['scenes'],cat);sc1,sc2=cfg['scenes']
        for sc in (sc1,sc2):
            l.check(sc)
            d=NaturalDirector(sc,[],cfg['characters'],cfg['seed']);t=CameraTrack(sc,d)
            cams.append({'scene':'script-'+sc['id'],**t.audit()})
            grain=field_noise(360,640,cfg['seed']);bg=background((360,640),sc,setting_seed(cfg['seed'],sc['location']))
            im,_,_,mode,_=render_frame(sc,cfg,d,1.3,round(1.3*RATE),bg,grain,None,t)
            stills.append((im,f"same garden · {sc['id']}"))
        assert not l.warnings
        same_location=(l.shots[0]['setting_seed']==l.shots[1]['setting_seed'])
        assert choose(sc1,sc2)['style']=='cut'
        bad=copy.deepcopy(sc2);bad['id']='bad';cid=bad['cast'][0]['character'];bad['profiles'][cid]['skin']='#ffffff'
        try:l.check(bad)
        except ValueError:drift_rejected=True
        else:drift_rejected=False
    report={'status':'PASS','engine':'V7','video_rendered':False,'audio_file_rendered':False,'continuity':ledger.report(),'repeat_setting_seed':same_location,'mutation_rejected':drift_rejected,
            'camera':cams,'edits':edits,'sound':sound,'human_visual_and_listening_review_required':True}
    if not (same_location and drift_rejected and all(x['status']=='PASS' for x in cams+sound)):report['status']='FAIL'
    # Show scene/action stills and repeated setting; no temporal media.
    w,h=220,392;sheet=Image.new('RGB',(4*w,2*(h+29)),(242,231,212));dr=ImageDraw.Draw(sheet)
    for i,(im,label) in enumerate(stills):
        x=i%4*w;y=i//4*(h+29);sheet.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y));dr.text((x+6,y+h+8),label.replace('·','/'),fill=(43,46,42))
    sheet.save(out/'V7-cinema-stills.png')
    # Actual outgoing/current frames and transition samples, no ghosts under dialogue.
    a,b=stills[0][0],stills[1][0];g=field_noise(360,640,108);ed={'style':'watercolor-bloom','duration':.42}
    trans=Image.new('RGB',(5*144,256+28),(242,231,212));dr=ImageDraw.Draw(trans)
    for i,u in enumerate((0,.25,.5,.75,1)):
        im=blend(a,b,u*ed['duration'],ed,g);trans.paste(im.resize((144,256)),(i*144,0));dr.text((i*144+8,263),f'{int(u*100)}%',fill=(43,46,42))
    trans.save(out/'V7-transition-stills.png')
    dump(out/'V7-cinema-QA.json',report)
    print(json.dumps({'status':report['status'],'camera_samples':sum(q['samples'] for q in cams),'max_crop':max(q['max_protected_crop_world'] for q in cams),'max_pan':max(q['max_pan_world_per_second'] for q in cams),
          'profile_count':report['continuity']['profile_count'],'events':sum(len(q['events']) for q in sound),'minimum_dialogue_to_background_db':min(q['minimum_dialogue_to_background_db'] for q in sound),'voice_cues':sum(len(q['dialogue']) for q in sound)},indent=2))
    if report['status']!='PASS':raise RuntimeError('V7 cinema QA failed')
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);run(a.out)
if __name__=='__main__':main()
