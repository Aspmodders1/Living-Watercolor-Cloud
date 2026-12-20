"""V8 off-screen narrator screenplay. No model calls or media in this module."""
import copy,hashlib,math,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'cinema-v7'),str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'v2')]
from screenplay import parse_script as parse_v7
from story import LOCATION_HI,LOCATIONS,EMO_HI,validate_actions,chapters
from catalog import load_catalog,generate,require
from continuity import canonical
from motion import EMOTIONS
from action_motion import ACTIONS
NARRATOR='__narrator__' # deliberately impossible catalog actor ID
NAMES={'वाचक','कथावाचक','narrator','narration'}
OPTIONS={'वाचन','narration-mode','वाचक-आवाज़','narrator-voice','विराम','pause','पात्र','cast'}
NARR_EMOTION={**EMO_HI,'रहस्य':'suspense','डर':'fear','गंभीर':'serious','उत्साह':'excited','भावुक':'emotional'}
NARR_STYLES={'calm':'chat','suspense':'fear','fear':'fear','worried':'fear','sad':'sad','happy':'happy','serious':'clear','excited':'happy','emotional':'sad','wonder':'surprise','kind':'chat','curious':'surprise','anger':'clear','focused':'clear'}
def role(q):return 'narrator' if q['character']==NARRATOR else 'character'
def cues(sc):
    allq={q['id']:q for q in sc.get('dialogue',[])+sc.get('narration',[])}
    if 'speech_order' in sc:
        order=sc['speech_order'];require(len(order)==len(set(order)) and set(order)==set(allq),'Invalid speech order')
        return [allq[k] for k in order]
    return sorted(allq.values(),key=lambda q:q['at'])
def gap(prev,cur):
    return .23 if role(prev)!=role(cur) else .18
def estimate(text):
    # Budget multilingual graphemes conservatively. Exact timing uses recorded sample counts later.
    return max(1.0,len(text.split())*.43+.45,len(text)/18+.28)
def is_special(tag):return canonical(re.split(r'\s*\[',tag,1)[0]) in NAMES|OPTIONS
def parse_script(text,seed=108,width=540,fps=30):
    if not any(':' in l and is_special(l.split(':',1)[0].strip()) for l in text.splitlines()):
        return parse_v7(text,seed=seed,width=width,fps=fps)
    catalog=load_catalog(ROOT/'character-engine/demo-catalog.json')
    names={canonical(p['name']):cid for cid,p in catalog.items()};names.update({canonical(cid):cid for cid in catalog})
    voices={k:('female' if k in {'tara','meera','naina','dadi'} else 'male') for k in catalog}
    settings={'mode':'on','gender':'male','model_voice':'Svara Hindi; narrator role fixed across story'}
    scs=[];current=None;title='Hindi screenplay';prior=None;directive_seen={}
    def actor(name):
        name=' '.join(name.strip().split());key=canonical(name)
        require(name and key not in NAMES|OPTIONS and len(name)<=80,'Reserved or invalid actor name')
        if key not in names:
            cid='person-'+hashlib.sha256(key.encode()).hexdigest()[:10]
            v=int(hashlib.sha256((str(seed)+key).encode()).hexdigest()[:8],16)&0x7fffffff
            catalog[cid]=generate(cid,name,v);names[key]=cid;voices[cid]='male'
        return names[key]
    def new(loc):
        require(loc in LOCATIONS,'Unknown location: '+loc)
        return {'id':f'scene-{len(scs)+1:03d}','duration':3,'location':loc,'mood':'warm','weather':'breeze','camera':{'from':1.,'to':1.15,'focus':[360,740]},'cast':[],'dialogue':[],'narration':[],'speech_order':[],'staged':[],'actions_raw':[],'emotions':{},'pending':[],'pause':0.}
    def finish():
        nonlocal prior
        if current is None:return
        pending=current.pop('pending');tail=current.pop('pause')
        chars=list(dict.fromkeys(current.pop('staged')+[q['character'] for q in pending if role(q)=='character']))
        require(1<=len(chars)<=3,'Scene needs 1–3 visible actors; for narration-only use पात्र: राम')
        acts=current.pop('actions_raw');emotions=current.pop('emotions')
        for i,cid in enumerate(chars):
            x=360 if len(chars)==1 else 180+i*360/(len(chars)-1)
            a={'character':cid,'motion':'idle','emotion':emotions.get(cid,'calm'),'from':[x,1100,1.5],'to':[x,1100,1.5],'facing':1 if i==0 else -1,'actions':[]}
            if prior and prior['location']==current['location'] and set(chars)=={b['character'] for b in prior['cast']}:
                old=next(b for b in prior['cast'] if b['character']==cid);a['from']=old['to'].copy();a['to']=old['to'].copy();a['facing']=old['facing']
            current['cast'].append(a)
        for name,kind,lo,hi,target in acts:
            cid=actor(name);require(cid in chars,'Action performer not in visible cast')
            rec={'kind':kind,'from':lo,'to':hi}
            if target:rec['target']=actor(target)
            next(a for a in current['cast'] if a['character']==cid)['actions'].append(rec)
        # Narrator remains offscreen. The user owns the story text; only optional
        # factual first-speaker identification is generated, never invented plot.
        if settings['mode']=='off':pending=[q for q in pending if role(q)=='character']
        elif settings['mode']=='intro':
            first=next((i for i,q in enumerate(pending) if role(q)=='character'),None)
            if first==0:
                q=pending[0];intro=catalog[q['character']]['name']+(' ने पूछा।' if q['text'].rstrip().endswith('?') else ' ने कहा।')
                pending.insert(0,{'character':NARRATOR,'text':intro,'emotion':'calm','pause_before':q.get('pause_before',0.),'auto_intro':True})
                q['pause_before']=0.
        cursor=.30;prev=None
        for i,q in enumerate(pending,1):
            if prev:cursor+=gap(prev,q)
            cursor+=q.get('pause_before',0.)
            q.update(id=f'{current["id"]}-{i:02d}',at=round(cursor,3),max=round(estimate(q['text']),3))
            cursor+=q['max'];current['speech_order'].append(q['id'])
            current['narration' if role(q)=='narrator' else 'dialogue'].append(q);prev=q
        current['tail_pause']=tail
        current['duration']=max(3,math.ceil(cursor+tail+.30),math.ceil(max((q[3] for q in acts),default=0)+.25))
        require(current['duration']<=20,'Split long narration or dialogue into more स्थान: scenes (20 seconds estimated max)')
        validate_actions(current);scs.append(current);prior=current
    # Global directives are parsed first so a trailing toggle cannot partially disable a story.
    for line in text.splitlines():
        if ':' not in line:continue
        k,v=(x.strip() for x in line.split(':',1));k=canonical(k)
        if k in ('वाचन','narration-mode'):
            opt={'चालू':'on','बंद':'off','संकेत':'intro','on':'on','off':'off','intro':'intro'}.get(canonical(v))
            require(opt is not None,'Narration mode: चालू / बंद / संकेत')
            require('mode' not in directive_seen or directive_seen['mode']==opt,'Conflicting narration mode directives')
            directive_seen['mode']=opt;settings['mode']=opt
        if k in ('वाचक-आवाज़','narrator-voice'):
            opt={'पुरुष':'male','महिला':'female','male':'male','female':'female'}.get(canonical(v))
            require(opt is not None,'Narrator voice must be male or female')
            require('gender' not in directive_seen or directive_seen['gender']==opt,'Conflicting narrator voice directives')
            directive_seen['gender']=opt;settings['gender']=opt
    for lineno,line in enumerate(text.splitlines(),1):
        if not line.strip():continue
        require(':' in line,f'Line {lineno}: use Label: text')
        tag,value=(x.strip() for x in line.split(':',1));key=canonical(tag);require(tag and value,f'Empty line {lineno}')
        if key in ('वाचन','narration-mode','वाचक-आवाज़','narrator-voice'):continue
        if key in ('शीर्षक','title'):title=value;continue
        if key in ('स्थान','scene'):
            finish();current=new(LOCATION_HI.get(value,value));continue
        if current is None:current=new('village')
        if key in ('पात्र','cast'):
            for name in value.split(','):current['staged'].append(actor(name))
            continue
        if key in ('विराम','pause'):
            p=float(value);require(math.isfinite(p) and 0<=p<=3 and current['pause']+p<=3,'Pause must total 0–3 seconds');current['pause']+=p;continue
        if key in ('आवाज़','voice'):
            parts=[x.strip() for x in value.split(',')];require(len(parts)==2 and parts[1] in ('male','female'),'Voice: name, male/female')
            voices[actor(parts[0])]=parts[1];continue
        if key in ('क्रिया','action'):
            p=[x.strip() for x in value.split(',')];require(len(p) in (4,5) and p[1] in ACTIONS-{'pick','carry','place','reach'},'Action: name, action, start, end[, partner]')
            lo,hi=float(p[2]),float(p[3]);require(math.isfinite(lo) and math.isfinite(hi) and 0<=lo<hi<=20,'Invalid action interval')
            current['actions_raw'].append((p[0],p[1],lo,hi,p[4] if len(p)==5 else None));continue
        m=re.fullmatch(r'(.+?)\s*\[([^]]+)\]',tag);name=m[1].strip() if m else tag
        em=m[2].strip() if m else 'calm';require(len(value)<=200,'Split speech lines longer than 200 characters')
        if canonical(name) in NAMES:
            e=NARR_EMOTION.get(em,em);require(e in NARR_STYLES,'Unknown narrator emotion')
            q={'character':NARRATOR,'text':value,'emotion':e,'auto_intro':False}
        else:
            cid=actor(name);e=EMO_HI.get(em,em);require(e in EMOTIONS,'Unknown character emotion')
            current['emotions'][cid]=e;q={'character':cid,'text':value,'emotion':e,'gesture':{'worried':'chest','happy':'celebrate','anger':'point','sad':'grief','kind':'reassure'}.get(e,'question')}
        q['pause_before']=current['pause'];current['pause']=0.;current['pending'].append(q)
    finish();raw={'format':'lwc-studio-v5','engine':'V8','title':title,'language':'hi','seed':seed,'width':width,'fps':fps,'scenes':scs,'voices':voices,'narrator':settings}
    validate_story(raw);return raw,{'format':'lwc-character-catalog-v1','profiles':catalog}

def validate_story(raw):
    from story import validate_story as old
    if 'narrator' not in raw:return old(raw)
    require(raw['format']=='lwc-studio-v5' and raw['language']=='hi' and raw['fps'] in (24,30) and raw['width'] in (360,540,720),'Invalid story format')
    scs=raw['scenes'];ids=[s['id'] for s in scs];qs=[q for s in scs for q in cues(s)]
    require(1<=len(ids)<=600 and len(ids)==len(set(ids)) and len({q['id'] for q in qs})==len(qs),'Invalid story/scene/cue count')
    require(qs and all(3<=s['duration']<=20 for s in scs) and sum(s['duration'] for s in scs)<=1800,'No spoken lines or duration limit exceeded')
    require(1<=len(raw['title'])<=120,'Invalid title')
    for s in scs:
        require(NARRATOR not in {a['character'] for a in s['cast']},'Narrator cannot be a visible character')
        require(all(q['character']==NARRATOR for q in s.get('narration',[])) and all(q['character']!=NARRATOR for q in s['dialogue']),'Narrator role mismatch')
    return chapters(scs)
