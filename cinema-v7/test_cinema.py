import sys,unittest,copy,math,tempfile,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'motion-v6'),str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab'),str(ROOT)]
from continuity import Continuity,setting_seed
from screenplay import parse_script
from story import read_json,compile_chapter,dump
from qa_motion import demo_scenes
from framing import CameraTrack,viewport
from transitions import choose,blend
from soundstage import event_plan,mix,duck_curve,step_end,effect
from pipeline import RATE
from PIL import Image
import numpy as np
class CinemaTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.raw=read_json(ROOT/'studio/demo-story.json');cls.cat=ROOT/'character-engine/demo-catalog.json';cls.demos=demo_scenes()
 def test_all_profiles(self):
    ledger=Continuity(self.raw,self.cat)
    for sc,*_ in self.demos:ledger.check(sc)
    q=ledger.report();self.assertEqual(q['profile_count'],9);self.assertEqual(q['scene_count'],5)
    self.assertEqual(len(q['identity_lock']['meera']['wardrobes']),2)
 def test_mutated_identity_rejected(self):
    sc=copy.deepcopy(self.demos[0][0]);sc['profiles']['tara']['face']='square' if sc['profiles']['tara']['face']!='square' else 'long'
    with self.assertRaises(ValueError):Continuity(self.raw,self.cat).check(sc)
 def test_wardrobe_mutation(self):
    sc=copy.deepcopy(self.demos[0][0]);sc['profiles']['tara']['outfit']['primary']='#000000'
    with self.assertRaises(ValueError):Continuity(self.raw,self.cat).check(sc)
 def test_repeat_setting_seed(self):
    self.assertEqual(setting_seed(108,'garden'),setting_seed(108,'garden'));self.assertNotEqual(setting_seed(108,'garden'),setting_seed(108,'room'))
 def test_script_alias_and_stage_continuity(self):
    raw,cat=parse_script('स्थान: बगीचा\nAlice: नमस्ते।\nतारा: चलो।\nस्थान: बगीचा\nतारा: आओ।\nＡＬＩＣＥ: ठीक है।')
    a,b=raw['scenes'];self.assertEqual(set(x['character'] for x in a['cast']),set(x['character'] for x in b['cast']))
    for x in a['cast']:
        y=next(y for y in b['cast'] if x['character']==y['character']);self.assertEqual(x['to'],y['from']);self.assertEqual(x['facing'],y['facing'])
 def test_dialogue_is_not_rewritten(self):
    raw,_=parse_script('स्थान: कमरा\nतारा: अरे,  यह क्या है?')
    self.assertEqual(raw['scenes'][0]['dialogue'][0]['text'],'अरे,  यह क्या है?')
 def test_camera_all_demo_shots(self):
    for sc,d,tl,_ in self.demos:
        c=CameraTrack(sc,d,tl,hz=16);q=c.audit(hz=30);self.assertEqual(q['status'],'PASS');self.assertEqual(q['max_protected_crop_world'],0)
 def test_viewport_edge(self):
    for b in [(0,0,250,600),(480,710,720,1280),(0,0,720,1280)]:
        v=viewport(370,700,1.7,b)
        self.assertTrue(v[0]<=b[0] and v[1]<=b[1] and v[2]>=b[2] and v[3]>=b[3]);self.assertAlmostEqual((v[2]-v[0])/(v[3]-v[1]),720/1280)
 def test_edit_before_dialogue(self):
    a=self.demos[0][0];b=copy.deepcopy(self.demos[1][0]);b['rows']=[{'local_start':.1}]
    self.assertEqual(choose(a,b)['style'],'cut')
    b['rows']=[{'local_start':.5}];self.assertLessEqual(choose(a,b)['duration'],.4)
    b['location']=a['location'];self.assertEqual(choose(a,b)['style'],'cut')
 def test_edit_endpoints_no_double_exposure(self):
    a=Image.new('RGB',(20,36),(0,0,0));b=Image.new('RGB',(20,36),(0,0,255));g=np.zeros((36,20),np.float32)
    for style in ('paper-dissolve','watercolor-bloom'):
        edit={'style':style,'duration':.4}
        self.assertEqual(blend(a,b,0,edit,g).tobytes(),a.tobytes());self.assertEqual(blend(a,b,.4,edit,g).tobytes(),b.tobytes())
        self.assertEqual(blend(a,b,.2,edit,g).getpixel((0,0)),(246,232,208))
 def test_contact_onsets(self):
    sc,d,*_=self.demos[4];events=event_plan(sc,d);p=sc['studio_prop']
    for k in ('pickup','release'):
        e=next(e for e in events if e['kind']=='lantern-'+k)
        self.assertEqual(e['sample'],round(p[k]*RATE))
    for cid,g in d.gaits.items():
        for items in g.events.values():
            for _,end,_ in items:self.assertAlmostEqual(g.root(step_end(g,end))[1],end,places=8)
 def test_jump_and_hug_timing(self):
    sc,d,*_=self.demos[0];q=next(q for a in sc['cast'] for q in a['actions'] if q['kind']=='jump');e=next(e for e in event_plan(sc,d) if e['kind']=='landing')
    self.assertEqual(e['sample'],round((q['from']+.78*(q['to']-q['from']))*RATE))
    sc,d,*_=self.demos[2];self.assertTrue(any(e['source'].startswith('hug-approach') for e in event_plan(sc,d)));self.assertTrue(any(e['kind']=='cloth' for e in event_plan(sc,d)))
 def test_click_free_effects(self):
    for sc,d,*_ in self.demos:
        for e in event_plan(sc,d):
            x=effect(e,sc['location'],108);self.assertEqual(float(x[0]),0);self.assertEqual(float(x[-1]),0);self.assertTrue(np.array_equal(x,effect(e,sc['location'],108)))
 def test_duck_envelope(self):
    a,b=RATE,2*RATE;x=duck_curve([{'start_sample':a,'end_sample':b}],3*RATE)
    self.assertEqual(float(x[a]),1);self.assertEqual(float(x[b]),1);self.assertEqual(float(x[0]),0);self.assertLess(float(max(abs(np.diff(x)))),.001)
 def test_sound_preserves_exact_voice_clock(self):
    for sc,d,*_ in self.demos:
        offset=sc['start_sample'];rows=[{**r,'start_sample':r['start_sample']-offset,'end_sample':r['end_sample']-offset} for r in sc['rows']]
        x,q=mix({'scenes':[{**sc,'start_sample':0}],'seed':108},rows,sc['samples'],[d])
        self.assertEqual(len(x),sc['samples']);self.assertEqual(q['status'],'PASS');self.assertTrue(all(r['same_clock'] for r in q['dialogue']))
if __name__=='__main__':unittest.main()
