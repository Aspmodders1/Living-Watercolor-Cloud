"""Compile a multi-character storyboard without modifying the stable V2/V3 renderers."""
import sys,copy,json,tempfile,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'v2'),str(ROOT/'v3')]
from compile_story import compile_story
from catalog import load_catalog,resolve,AGES,require,identity_hash
from motion import EMOTIONS,GESTURES

def compile_cast(story_path,catalog_path):
    raw=json.loads(Path(story_path).read_text(encoding='utf-8'));catalog=load_catalog(catalog_path)
    require(raw.get('format')=='lwc-character-story-v1','Unsupported story format')
    require(isinstance(raw.get('scenes'),list) and 1<=len(raw['scenes'])<=12,'Invalid scene count')
    require(raw.get('fps') in (24,30),'Only exact 24/30 FPS clock')
    require(raw.get('width') in (360,540,720),'Unsupported width')
    cfg={k:raw[k] for k in ('title','language','seed','width','fps')};scenes=[];used={};ids=set();total=0;gestures={}
    for scene in raw['scenes']:
        sc=copy.deepcopy(scene);require(sc['id'] not in ids,'Duplicate scene ID');ids.add(sc['id'])
        legacy={};resolved={}
        for actor in sc['cast']:
            cid=actor['character'];require(cid in catalog,'Unknown character ID')
            p=resolve(catalog,cid,actor.get('outfit','default'));resolved[cid]=p;used[cid]=catalog[cid]
            outfit=p['outfit'];legacy[cid]={'name':p['name'],'hair':'short','skin':p['skin'],'hair_color':p['hair_color'],
                  'coat':outfit['primary'],'scarf':outfit['secondary'],'pants':outfit['bottom'],'voice':{'variant':'f1','pitch':50,'speed':150}}
            require(actor['emotion'] in EMOTIONS,'Invalid emotion')
            for k in ('from','to'):
                x,y,z=actor[k];require(type(z) in (int,float),'Invalid stage scale')
                actor[k]=[x,y,z*AGES[p['age']][0]]
        # Validate each shot with original stable compiler, accepting more characters across shots.
        val=copy.deepcopy(sc)
        for actor in val['cast']:
            if actor['emotion'] not in ('curious','kind','worried','focused','sad','happy','calm'):actor['emotion']='calm'
        for cue in sc.get('dialogue',[]):
            q=cue['id'];require(isinstance(q,str) and re.fullmatch('[a-z0-9_-]{1,36}',q) and q not in gestures,'Invalid/duplicate dialogue ID')
            gest=cue.get('gesture','question');require(gest in GESTURES,'Unknown gesture');gestures[q]=gest
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'scene.json';p.write_text(json.dumps({**cfg,'characters':legacy,'scenes':[val]},ensure_ascii=False))
            compile_story(p)
        sc['start']=total;sc['profiles']=resolved;scenes.append(sc);total+=sc['duration']
    require(total<=60,'Authored character demo limited to 60 seconds')
    return {**cfg,'characters':used,'scenes':scenes,'duration':total}, {'gestures':gestures,'scenes':{}}

def validate_alignment(cfg,alignment):
    wanted=[(d['id'],s['id'],d['character'],d['text']) for s in cfg['scenes'] for d in sorted(s['dialogue'],key=lambda d:d['at'])]
    got=[(c['id'],c['scene_id'],c['character'],c['text']) for c in alignment['cues']]
    require(wanted==got,'Alignment IDs, scene, speaker and exact text must match')
