"""Bounded Hindi screenplay compiler, validated staging and chapter planning."""
import copy,hashlib,json,math,re,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'v2')]
from catalog import load_catalog,generate,AGES,require
from compile_cast import compile_cast
from action_motion import ACTIONS
from visual import LOCATIONS,BASE
from motion import EMOTIONS
from pipeline import read_json,dump
def chapters(sc,limit=30):
    total=0;group=[];out=[]
    for s in sc:
        sec=s['duration']
        if group and total+sec>limit:out.append(group);group=[];total=0
        group.append(s);total+=sec
    if group:out.append(group)
    return out
def validate_actions(sc):
    names={a['character'] for a in sc['cast']}
    for a in sc['cast']:
        prev=0
        for q in a.get('actions',[]):
            require(q['kind'] in ACTIONS,'Unknown action')
            require(0<=prev<=q['from']<q['to']<=sc['duration'] and q['to']-q['from']>=.5,'Invalid or overlapping action')
            require(a['motion']=='idle' or q['from']>=sc['duration']*a.get('arrive',1),'Action must follow locomotion')
            if q['kind']=='hug':require(q.get('target') in names-{a['character']},'Missing hug partner')
            if q['kind'] in ('pick','carry','place','reach'):require(sc.get('studio_prop',{}).get('owner')==a['character'],'Missing object track')
            prev=q['to']
    prop=sc.get('studio_prop')
    if prop:
        require(prop['owner'] in names and 0<=prop['pickup']<prop['release']<=sc['duration'],'Invalid prop contact interval')
        a=next(a for a in sc['cast'] if a['character']==prop['owner'])
        pick=next((q for q in a.get('actions',[]) if q['kind']=='pick'),None)
        place=next((q for q in a.get('actions',[]) if q['kind']=='place'),None)
        require(pick and place and abs(prop['pickup']-(pick['from']+.48*(pick['to']-pick['from'])))<.001 and abs(prop['release']-(place['from']+.52*(place['to']-place['from'])))<.001,'Object ownership must change at contact')
def compile_chapter(raw,scenes,catalog_path):
    staged=copy.deepcopy(scenes)
    for s in staged:
        require(s['location'] in LOCATIONS,'Unknown location')
        validate_actions(s);s['location']=BASE.get(s['location'],s['location'])
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'chapter.json';dump(f,{**raw,'format':'lwc-character-story-v1','scenes':staged})
        cfg,b=compile_cast(f,catalog_path)
    for original,s in zip(scenes,cfg['scenes']):s['location']=original['location']
    return cfg,b
def validate_story(raw):
    require(raw.get('format')=='lwc-studio-v5','Invalid format')
    require(raw.get('language')=='hi' and raw.get('fps') in (24,30) and raw.get('width') in (360,540,720),'Invalid format settings')
    ids=[s['id'] for s in raw['scenes']];cues=[q['id'] for s in raw['scenes'] for q in s.get('dialogue',[])]
    require(1<=len(ids)<=600 and len(ids)==len(set(ids)) and len(cues)==len(set(cues)),'Duplicate scene/cue or maximum scene count exceeded')
    require(sum(s['duration'] for s in raw['scenes'])<=1800,'30 minute authored duration maximum')
    require(all(3<=s['duration']<=20 for s in raw['scenes']),'Scene length 3–20 secs')
    require(bool(cues),'At least one spoken line required')
    return chapters(raw['scenes'])
LOCATION_HI={'गाँव':'village','गांव':'village','जंगल':'grove','कमरा':'room','बगीचा':'garden','बाजार':'market','बाज़ार':'market','नदी':'river','पुल':'bridge','रास्ता':'path'}
EMO_HI={'खुश':'happy','दुखी':'sad','चिंतित':'worried','गुस्सा':'anger','शांत':'calm','हैरान':'wonder','दयालु':'kind','उत्सुक':'curious'}
def parse_script(script,seed=108,width=540,fps=30):
    """Explicit scenes and speakers. Never guess narration or silently discard lines."""
    catalog=load_catalog(ROOT/'character-engine/demo-catalog.json');names={p['name'].casefold():k for k,p in catalog.items()}
    names.update({k:k for k in catalog})
    voices={k:('female' if k in {'tara','meera','naina','dadi'} else 'male') for k in catalog}
    scs=[];current=None;title='Hindi screenplay'
    def actor(name):
        key=name.casefold()
        if key not in names:
            cid='person-'+hashlib.sha256(name.encode()).hexdigest()[:10]
            v=int(hashlib.sha256((str(seed)+name).encode()).hexdigest()[:8],16)&0x7fffffff
            catalog[cid]=generate(cid,name,v);names[key]=cid;voices[cid]='female' if 'female' in name.lower() else 'male'
        return names[key]
    def new(loc):
        require(loc in LOCATIONS,'Unknown location: '+loc)
        return {'id':f'scene-{len(scs)+1:03d}','duration':3,'location':loc,'mood':'warm','weather':'breeze','camera':{'from':1.,'to':1.15,'focus':[360,740]},'cast':[],'dialogue':[]}
    def finish():
        if not current:return
        require(current['dialogue'],'Scene needs dialogue')
        chars=list(dict.fromkeys(q['character'] for q in current['dialogue']))
        require(len(chars)<=3,'At most three characters per scripted scene')
        for i,cid in enumerate(chars):
            x=360 if len(chars)==1 else 180+i*360/(len(chars)-1)
            a={'character':cid,'motion':'idle','emotion':current.get('emotions',{}).get(cid,'calm'),'from':[x,1100,1.5],'to':[x,1100,1.5],'facing':1 if i==0 else -1,'actions':[]}
            current['cast'].append(a)
        current.pop('emotions',None)
        actions=current.pop('stage_actions',[])
        for name,kind,start,end,target in actions:
            cid=actor(name);require(cid in chars,'Action performer must speak in that scene')
            rec={'kind':kind,'from':start,'to':end}
            if target:rec['target']=actor(target)
            next(a for a in current['cast'] if a['character']==cid)['actions'].append(rec)
        cursor=.35
        for q in current['dialogue']:
            estimate=max(1.1,len(q['text'].split())*.46+.55)
            q.update(at=round(cursor,3),max=round(estimate,3));cursor+=estimate+.3
        current['duration']=max(3,math.ceil(cursor+.5),math.ceil(max((q[3] for q in actions),default=0)+.25))
        require(current['duration']<=20,'Split long scenes with a new स्थान: line')
        validate_actions(current);scs.append(current)
    for lineno,line in enumerate(script.splitlines(),1):
        line=line.strip()
        if not line:continue
        require(':' in line,f'Line {lineno}: use Name: dialogue or स्थान: location')
        label,value=(x.strip() for x in line.split(':',1));require(label and value,f'Empty line {lineno}')
        if label in ('शीर्षक','title'):title=value;continue
        if label in ('स्थान','scene'):
            finish();current=new(LOCATION_HI.get(value,value));continue
        if current is None:current=new('village')
        if label in ('क्रिया','action'):
            parts=[x.strip() for x in value.split(',')]
            require(len(parts) in (4,5),'Action: name, kind, start, end[, partner]')
            name,kind,lo,hi=parts[:4]
            require(kind in ACTIONS-{'pick','carry','place','reach'},'Script object actions require JSON staging')
            current.setdefault('stage_actions',[]).append((name,kind,float(lo),float(hi),parts[4] if len(parts)==5 else None));continue
        if label in ('आवाज़','voice'):
            parts=[x.strip() for x in value.split(',')]
            require(len(parts)==2 and parts[1] in ('male','female'),'Voice: name, male/female')
            voices[actor(parts[0])]=parts[1];continue
        # Optional explicit emotional acting cue: मीरा [चिंतित]: dialogue
        m=re.fullmatch(r'(.+?)\s*\[([^]]+)\]',label);name=m[1].strip() if m else label
        cid=actor(name);emo=EMO_HI.get(m[2],m[2]) if m else 'calm';require(emo in EMOTIONS,'Unknown emotion')
        require(0<len(value)<=200,'Dialogue must be 1–200 characters')
        current.setdefault('emotions',{})[cid]=emo
        current['dialogue'].append({'id':f'{current["id"]}-{len(current["dialogue"])+1:02d}','character':cid,'text':value,'gesture':{'worried':'chest','happy':'celebrate','anger':'point','sad':'grief','kind':'reassure'}.get(emo,'question')})
    finish()
    require(1<=len(title)<=120,'Title too long')
    raw={'format':'lwc-studio-v5','title':title,'language':'hi','seed':seed,'width':width,'fps':fps,'scenes':scs,'voices':voices};validate_story(raw)
    return raw,{'format':'lwc-character-catalog-v1','profiles':catalog}
def cache_alignment(raw,source):
    # Exact text only; never mismatch audio. User-selected speaker assignment is explicit.
    index={c['text']:c for c in source['cues']};out=[];missing=[]
    for s in raw['scenes']:
        for q in sorted(s['dialogue'],key=lambda q:q['at']):
            hit=index.get(q['text'])
            if not hit:missing.append(q['id']);continue
            out.append({**copy.deepcopy(hit),'id':q['id'],'scene_id':s['id'],'character':q['character'],'recast_for_rig_test':True})
    if missing:raise ValueError('New text needs neural speech generation: '+', '.join(missing))
    return {**source,'cues':out,'provenance':'Exact-text reuse of approved original Hindi demo PCM; character voice casting is provisional'}
