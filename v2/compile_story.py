"""Validate and compile structured beats into a bounded scene and dialogue timeline."""
import json, re, math
from pathlib import Path
LOCATIONS={'path','bridge','grove','village'}
MOODS={'dusk','storm','night','warm'}
WEATHER={'breeze','rain','fireflies','clear'}
MOTIONS={'walk','run','idle'}
EMOTIONS={'curious','kind','worried','focused','sad','happy','calm'}
def require(condition,message):
    if not condition:raise ValueError(message)
def valid_num(x,lo,hi):return type(x) in (int,float) and math.isfinite(x) and lo<=x<=hi
def compile_story(path):
    s=json.loads(Path(path).read_text(encoding='utf-8'))
    require(s.get('language')=='hi','V2 currently supports Hindi speech')
    require(s.get('width') in (360,540,720),'Unsupported width')
    require(s.get('fps') in (12,24,30),'Unsupported frame rate')
    require(type(s.get('seed')) is int and 0<=s['seed']<=1000000,'Invalid seed')
    require(isinstance(s.get('title'),str) and 0<len(s['title'])<=120,'Missing title')
    chars=s['characters'];require(isinstance(chars,dict) and 1<=len(chars)<=6,'1 to 6 characters needed')
    for cid,c in chars.items():
        require(re.fullmatch(r'[a-z0-9_-]{1,30}',cid),'Invalid character identifier')
        require(c['hair'] in {'braid','short'},'Unsupported hair rig')
        for key in ('skin','hair_color','coat','scarf','pants'):
            require(re.fullmatch(r'#[0-9A-Fa-f]{6}',c[key]),'Invalid character color')
        v=c['voice'];require(v['variant'] in {'f1','f2','f3','m1','m2','m3','m4'},'Unsupported voice variant')
        require(type(v['pitch']) is int and 30<=v['pitch']<=75 and type(v['speed']) is int and 120<=v['speed']<=190,'Invalid voice')
    require(isinstance(s['scenes'],list) and 1<=len(s['scenes'])<=12,'1 to 12 scenes required')
    total=0; ids=set(); all_cues=[]
    for sc in s['scenes']:
        sid=sc['id'];require(re.fullmatch(r'[a-z0-9_-]{1,40}',sid) and sid not in ids,'Invalid or duplicate scene ID');ids.add(sid)
        dur=sc['duration'];require(type(dur) is int and 3<=dur<=20,'Scene duration 3–20 seconds')
        require(sc['location'] in LOCATIONS and sc['mood'] in MOODS and sc['weather'] in WEATHER,'Unsupported stage setting')
        cast=sc['cast'];require(1<=len(cast)<=4,'1 to 4 actors per scene')
        names=set()
        for a in cast:
            cid=a['character'];require(cid in chars and cid not in names,'Unknown or duplicate cast character');names.add(cid)
            require(a['motion'] in MOTIONS and a['emotion'] in EMOTIONS,'Unsupported motion or emotion')
            for p in ('from','to'):
                x,y,z=a[p]; require(valid_num(x,-300,1020) and valid_num(y,450,1400) and valid_num(z,.35,3),'Actor coordinates out of range')
            require(valid_num(a.get('arrive',1),.05,1),'Invalid arrival fraction')
            require(a.get('facing',1) in (-1,1),'Invalid facing')
        cam=sc['camera']; require(valid_num(cam['from'],1,1.5) and valid_num(cam['to'],1,1.5),'Unsupported camera zoom')
        require(len(cam['focus'])==2 and valid_num(cam['focus'][0],0,720) and valid_num(cam['focus'][1],0,1280),'Invalid camera focus')
        prop=sc.get('prop')
        if prop:
            require(prop['type']=='lantern' and prop['owner'] in names and len(prop['glow'])==2 and all(valid_num(z,0,1) for z in prop['glow']),'Invalid prop')
        last=0
        sc['start']=total
        for cue in sorted(sc.get('dialogue',[]),key=lambda q:q['at']):
            require(cue['character'] in names,'Dialogue actor must be in cast')
            require(valid_num(cue['at'],0,dur) and valid_num(cue['max'],.3,dur) and cue['at']+cue['max']<=dur+.001,'Dialogue exceeds shot')
            require(cue['at']>=last-.001,'Overlapping dialogue windows')
            require(isinstance(cue['text'],str) and 0<len(cue['text'])<=200,'Invalid dialogue text')
            last=cue['at']+cue['max'];cue['absolute_at']=total+cue['at'];cue['scene_id']=sid;all_cues.append(cue)
        total+=dur
    require(total<=60,'V2 single cloud render limited to 60 seconds')
    s['duration']=total;s['dialogue_timeline']=all_cues
    return s
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('story');p.add_argument('--output',required=True);a=p.parse_args()
    result=compile_story(a.story);Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"Compiled {len(result['scenes'])} scenes, {result['duration']} seconds")
