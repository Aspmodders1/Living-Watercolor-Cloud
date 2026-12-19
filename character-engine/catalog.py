"""Validated deterministic character assets, with anatomy separated from wardrobe."""
from pathlib import Path
import json, hashlib, random, re, math, copy
ROOT=Path(__file__).resolve().parents[1]
AGES={
 # stature, head x/y, hip breadth, torso length, leg-length ratio, shoulder width
 'child':(.83,1.11,1.07,.82,.89,.86,.86),
 'teen':(1.00,.99,1.00,.94,1.0,1.00,.96),
 'adult':(1.20,.89,.97,1.02,1.08,1.12,1.08),
 'elder':(1.12,.94,1.00,1.01,1.02,1.06,.95)}
BUILDS={'slim':(.85,.84,.90),'average':(1.,1.,1.),'broad':(1.22,1.19,1.13),'soft':(1.12,1.23,1.02)}
FACES={'round','oval','square','heart','long','diamond'}
HAIR={'braid','short','bob','bun','curly','bald','long','side_part','wavy'}
EYES={'round','almond','soft','narrow'}
NOSES={'button','straight','wide','arched'}
BROWS={'soft','straight','thick','fine'}
FACIAL_HAIR={'none','moustache','beard','stubble'}
CLOTHES={'coat','kurta','dress','sweater','vest','shirt','sari','jacket'}
NECKWEAR={'none','scarf','dupatta'}
PATTERNS={'plain','stripe','checks','floral','woven'}
ACCESSORIES={'round_glasses','square_glasses','bindi','earrings','freckles','hairclip'}
HEX=re.compile(r'^#[0-9a-fA-F]{6}$')
ID=re.compile(r'^[a-z][a-z0-9_-]{0,29}$')

def require(ok,msg):
    if not ok:raise ValueError(msg)
def enum(d,k,vals):require(d.get(k) in vals,'Invalid '+k)
def hex_(x):return isinstance(x,str) and HEX.fullmatch(x) is not None
def signature(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def validate_outfit(o):
    require(isinstance(o,dict),'Outfit must be object')
    enum(o,'kind',CLOTHES);enum(o,'neckwear',NECKWEAR);enum(o,'pattern',PATTERNS)
    for k in ('primary','secondary','bottom','shoes'):require(hex_(o.get(k)),'Invalid outfit color '+k)
    require(set(o)<=set(('kind','neckwear','pattern','primary','secondary','bottom','shoes')),'Unknown outfit attribute')
def validate_profile(cid,p):
    require(isinstance(cid,str) and ID.fullmatch(cid),'Invalid character ID')
    require(isinstance(p,dict),'Invalid profile')
    require(isinstance(p.get('name'),str) and 1<=len(p['name'])<=80,'Invalid name')
    enum(p,'age',AGES);enum(p,'build',BUILDS);enum(p,'face',FACES);enum(p,'hair',HAIR)
    enum(p,'eyes',EYES);enum(p,'nose',NOSES);enum(p,'brows',BROWS);enum(p,'facial_hair',FACIAL_HAIR)
    for k in ('skin','hair_color','eye_color'):require(hex_(p.get(k)),'Invalid '+k)
    a=p.get('accessories');require(isinstance(a,list) and all(isinstance(x,str) and x in ACCESSORIES for x in a) and len(a)==len(set(a)),'Invalid accessories')
    require(not ('round_glasses' in a and 'square_glasses' in a),'Choose one glasses design')
    require(p['age']!='child' or p['facial_hair']=='none','Child facial hair must be none')
    require(type(p.get('seed')) is int and 0<=p['seed']<=2**31-1,'Invalid character seed')
    w=p.get('wardrobe');require(isinstance(w,dict) and 'default' in w and 1<=len(w)<=12,'Wardrobe requires default outfit')
    for name,o in w.items():require(ID.fullmatch(name),'Invalid wardrobe ID');validate_outfit(o)
    require(set(p)<=set(('name','age','build','face','hair','eyes','nose','brows','facial_hair','skin','hair_color','eye_color','accessories','seed','wardrobe')),'Unknown profile attribute')
def load_catalog(path):
    d=json.loads(Path(path).read_text(encoding='utf-8'));require(d.get('format')=='lwc-character-catalog-v1','Unsupported catalog format')
    p=d.get('profiles');require(isinstance(p,dict) and 1<=len(p)<=128,'1–128 profiles required')
    for cid,v in p.items():validate_profile(cid,v)
    return p
def identity_hash(p):
    # Clothes can change; anatomy, hair, identity seed and permanent design stay locked.
    return signature({k:v for k,v in p.items() if k!='wardrobe'})
def resolve(catalog,cid,outfit='default'):
    p=catalog[cid];require(outfit in p['wardrobe'],'Unknown wardrobe selection')
    return {**copy.deepcopy(p),'id':cid,'identity_hash':identity_hash(p),'outfit_id':outfit,'outfit':copy.deepcopy(p['wardrobe'][outfit])}
def generate(cid,name,seed,age='adult',overrides=None):
    """No API, no randomness across renders: the same seed generates the exact same profile."""
    require(age in AGES,'Invalid age');r=random.Random(seed)
    def choose(vals):return r.choice(sorted(vals))
    p={'name':name,'age':age,'seed':seed,'build':choose(BUILDS),'face':choose(FACES),
       'hair':choose(HAIR-({'bald'} if age=='child' else set())),'eyes':choose(EYES),'nose':choose(NOSES),'brows':choose(BROWS),
       'facial_hair':'none','skin':r.choice(['#D9A784','#AF7956','#865641','#E6B99B','#BE8869','#9F6B52']),
       'hair_color':r.choice(['#B2A99D','#817C74','#E1D9CB'] if age=='elder' else ['#463731','#302A29','#684A3B','#493F37']),
       'eye_color':r.choice(['#43352A','#6E5137','#4B5B52']),'accessories':[],
       'wardrobe':{'default':{'kind':choose(CLOTHES),'neckwear':choose(NECKWEAR),'pattern':choose(PATTERNS),
          'primary':r.choice(['#A36C58','#5F8590','#7D956F','#B79559','#8F789C','#B38383']),
          'secondary':r.choice(['#E2B985','#7E9E99','#D7CBC0','#846B65']),
          'bottom':'#5F696A','shoes':'#55463F'}}}
    for key,value in (overrides or {}).items():
        if value in (None,'auto'):continue
        if key in ('build','face','hair'):p[key]=value
        elif key in ('kind','pattern'):p['wardrobe']['default'][key]=value
        else:raise ValueError('Unsupported generation override '+key)
    validate_profile(cid,p);return p

def main():
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--id',required=True);a.add_argument('--name',required=True);a.add_argument('--seed',type=int,required=True);a.add_argument('--age',choices=AGES,default='adult');a.add_argument('--out',type=Path,required=True)
    for key,vals in [('build',BUILDS),('face',FACES),('hair',HAIR),('kind',CLOTHES),('pattern',PATTERNS)]:a.add_argument('--'+key,choices=['auto']+sorted(vals),default='auto')
    q=a.parse_args()
    p=generate(q.id,q.name,q.seed,q.age,{k:getattr(q,k) for k in ('build','face','hair','kind','pattern')})
    q.out.write_text(json.dumps({'format':'lwc-character-catalog-v1','profiles':{q.id:p}},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
