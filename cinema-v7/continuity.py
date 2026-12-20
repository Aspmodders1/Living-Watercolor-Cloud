"""Story-wide character/wardrobe/setting lock. No changes to existing catalog assets."""
import hashlib,unicodedata,math
from catalog import load_catalog,resolve,signature,identity_hash,require

def canonical(name):
    return ' '.join(unicodedata.normalize('NFKC',name).casefold().split())

def setting_seed(seed,location):
    # Geometry stays put when a location is revisited. Weather/mood still affect light.
    return int.from_bytes(hashlib.sha256(f'lwc-v7:{seed}:{location}'.encode()).digest()[:4],'big') & 0x7fffffff

class Continuity:
    def __init__(self,raw,catalog_path):
        self.raw=raw;self.catalog=load_catalog(catalog_path);self.cast={};self.shots=[];self.warnings=[]
        self.previous=None;self.names={}
        for cid,p in self.catalog.items():
            k=canonical(p['name'])
            require(k not in self.names or self.names[k]==cid, 'Ambiguous character name: '+p['name'])
            self.names[k]=cid
        self.voices=raw.get('voices',{})
        for cid,v in self.voices.items():require(cid in self.catalog and v in ('male','female'),'Invalid voice casting')
        self.seen=set()
    def check(self,sc):
        require(sc['id'] not in self.seen,'Repeated scene ID');self.seen.add(sc['id'])
        ids=[a['character'] for a in sc['cast']]
        require(len(ids)==len(set(ids)) and set(ids)==set(sc['profiles']),'Duplicate or mismatched stage cast')
        shot={'id':sc['id'],'location':sc['location'],'setting_seed':setting_seed(self.raw['seed'],sc['location']),'cast':{}}
        for actor in sc['cast']:
            cid=actor['character'];p=sc['profiles'][cid];outfit=actor.get('outfit','default')
            expected=resolve(self.catalog,cid,outfit)
            # Recompute from actual resolved paint attributes; don't trust a stale hash field.
            require(p==expected and p['identity_hash']==identity_hash(self.catalog[cid]),f'Identity or wardrobe drift for {cid}')
            core={'identity_hash':p['identity_hash'],'name':p['name'],'age':p['age'],'voice':self.voices.get(cid),'wardrobes':{}}
            e=self.cast.setdefault(cid,core)
            require(e['identity_hash']==core['identity_hash'],'Character changed across shots')
            h=signature(p['outfit']);e['wardrobes'][outfit]=h
            stage={'identity_hash':p['identity_hash'],'outfit':outfit,'outfit_hash':h,'from':actor['from'],'to':actor['to'],'facing':actor.get('facing',1)}
            shot['cast'][cid]=stage
            if self.previous and self.previous['location']==shot['location'] and cid in self.previous['cast']:
                prev=self.previous['cast'][cid]
                if prev['outfit_hash']!=h:self.warnings.append({'scene':sc['id'],'character':cid,'kind':'same-location wardrobe change','note':'Explicit outfit switch: use an edit/time jump, not a continuous dissolve.'})
                dist=math.dist(prev['to'][:2],stage['from'][:2])
                if dist>45 or abs(prev['to'][2]-stage['from'][2])>.12:self.warnings.append({'scene':sc['id'],'character':cid,'kind':'staging jump','distance_world':round(dist,2),'note':'Cut rather than imply continuous physical movement.'})
                if prev['facing']!=stage['facing']:self.warnings.append({'scene':sc['id'],'character':cid,'kind':'facing change','note':'Check screen direction.'})
        self.shots.append(shot);self.previous=shot
        return shot
    def report(self):
        return {'status':'PASS','profile_count':len(self.cast),'scene_count':len(self.shots),'identity_lock':self.cast,'shots':self.shots,'review_warnings':self.warnings,
                'scope':'One authored story, all scenes/chapters. Wardrobe changes are explicit; independent projects may use different catalogs.'}
