"""Episode 1 using approved V9 Google speech / acoustic alignment, custom stage and score."""
import sys,argparse,copy,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'production-v9'))
import render_google as v9
from google_provider import parse_google_script
from pipeline import dump,read_json
from catalog import validate_profile
import render_v8
import soundstage
import episode_rig as rig
from storytelling import validate_story,cues
from story import compile_chapter
from PIL import Image
from natural_motion import NaturalDirector
from collision import preflight
def prepare(width=720):
    raw,cat=parse_google_script((ROOT/'series-part1/story-hi.txt').read_text(),width=width)
    assert len(raw['scenes'])==len(rig.PLAN)
    profiles=cat['profiles']
    ids={p['name']:k for k,p in profiles.items()}
    for i,name in enumerate(('प्रिया','पायल')):
        cid=ids[name];p=copy.deepcopy(profiles['meera']);p.update(name=name,seed=501+i*43,age='teen',skin='#CA9775',hair='braid' if i==0 else 'bob',face='heart' if i==0 else 'round',hair_color='#403633',accessories=['hairclip'] if i==0 else ['earrings'],brows='soft',eyes='almond')
        profiles[cid]=p;validate_profile(cid,p)
    # The doctor's fixed white coat is used in the clinic only; father retains Dev's normal outfit.
    doctor=ids['डॉक्टर'];p=copy.deepcopy(profiles['dev']);p.update(name='डॉक्टर',age='adult',seed=814,hair='side_part',hair_color='#77716B',face='square',facial_hair='none',accessories=['round_glasses']);doc=copy.deepcopy(p['wardrobe']['default']);doc.update(kind='coat',primary='#E0DED2',secondary='#739B97',pattern='plain',neckwear='none');p['wardrobe']['clinic']=doc;profiles[doctor]=p;validate_profile(doctor,p)
    for sc,(pose,music,l,r) in zip(raw['scenes'],rig.PLAN):
        sc.update(episode_pose=pose,episode_music=music)
        if music=='suspense':sc['mood']='storm'
        for a in sc['cast']:
            if a['character']==ids['प्रिया']:a['emotion']=l
            elif a['character']==ids['पायल']:a['emotion']=r
            elif pose=='clinic':
                a['outfit']='clinic';a['emotion']='calm'
            elif pose=='savings':a['emotion']='worried'
    validate_story(raw)
    return raw,cat
def install():
    render_v8.render_frame=rig.render_frame;render_v8.paint_stage=rig.paint_stage;render_v8.background=rig.background;render_v8.CameraTrack=rig.TwinCamera
    soundstage.ambience=rig.ambience;soundstage.event_plan=rig.event_plan;soundstage.effect=rig.effect
    # The same camera bounds are used in actual audio/pose QA.
    v9.CameraTrack=rig.TwinCamera
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--width',type=int,choices=(360,540,720),default=720);p.add_argument('--max-new',type=int,default=12);p.add_argument('--preview',action='store_true');a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    raw,cat=prepare(a.width);catalog=a.out/'catalog.json';dump(catalog,cat);dump(a.out/'story.json',raw);install()
    if a.preview:
        from PIL import ImageDraw
        thumbs=[]
        for group in validate_story(raw):
            cfg,_=compile_chapter(raw,group,catalog)
            for sc in cfg['scenes']:
                d=NaturalDirector(sc,[],cfg['characters'],cfg['seed']);preflight(sc,d,hz=16)
                t=sc['duration']*.45
                im=rig.background((360,640),sc,108);rig.paint_stage(im,sc,d,t,0,None,108)
                v9.scene_lighting(im,sc,t);cam=rig.TwinCamera(sc,d);im,_=cam.paint(im,t);im=rig.episode_overlay(im,sc,t if rig.shot(sc)!='payal' else sc['duration']-.5)
                im.save(a.out/(sc['id']+'.png'));thumbs.append(im.resize((180,320)))
        grid=Image.new('RGB',(180*4,350*3),(235,229,215));dr=ImageDraw.Draw(grid)
        for i,im in enumerate(thumbs):
            x=i%4*180;y=i//4*350;grid.paste(im,(x,y));dr.text((x+5,y+322),rig.PLAN[i][0],fill=(40,36,35))
        grid.save(a.out/'preview-grid.jpg',quality=90)
        print('PREVIEW PASS',len(thumbs),sum(s['duration'] for s in raw['scenes']))
        return
    v9.produce(raw,catalog,a.out,a.width,1,a.max_new)
    (a.out/'Living-Watercolor-Studio-V9.mp4').replace(a.out/'Priya-Payal-Part-1.mp4')
    report=read_json(a.out/'studio-QA.json');report['episode']='Priya and Payal — Part 1';report['shared_body_rig']={'heads':2,'torsos':1,'arms':2,'legs':2,'separate_lip_sync':True,'shots':rig.PLAN};dump(a.out/'studio-QA.json',report)
if __name__=='__main__':main()
