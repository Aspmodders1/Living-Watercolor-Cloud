import copy,math,unittest
from pathlib import Path
from story import *
from action_motion import ActionDirector,prop_owned
from action_rig import geometry,paint
from PIL import Image
from visemes import SHAPES
class StudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=read_json(ROOT/'studio/demo-story.json');cls.catalog=ROOT/'character-engine/demo-catalog.json'
        cls.cfg,_=compile_chapter(cls.raw,cls.raw['scenes'],cls.catalog)
    def test_chapters(self):
        for length in (300,600,900,1800):
            sc=[{'duration':10} for _ in range(length//10)];chunks=chapters(sc)
            self.assertEqual(sum(s['duration'] for group in chunks for s in group),length)
            self.assertTrue(all(sum(s['duration'] for s in g)<=30 for g in chunks))
    def test_jump_stance_and_leg_length(self):
        sc=self.cfg['scenes'][0];d=ActionDirector(sc,[],self.cfg['characters'],108)
        s=d.sample('tara',6.65,0,SHAPES['REST'],'REST');self.assertGreater(s['air_height'],80)
        self.assertTrue(all(not v['planted'] for v in s['legs'].values()))
        for t in (5.6,5.85,6.65,7.45,7.7):
            state=d.sample('tara',t,0,SHAPES['REST'],'REST')
            for leg in geometry(sc['profiles']['tara'],state)['legs'].values():
                self.assertLess(leg['reach_error'],.1)
                self.assertAlmostEqual(math.dist(leg['hip'],leg['knee']),leg['l1'],places=5)
    def test_seated_and_ground(self):
        sc=self.cfg['scenes'][3];d=ActionDirector(sc,[],self.cfg['characters'],108)
        a=d.sample('dadi',0,0,SHAPES['REST'],'REST');b=d.sample('dadi',3,0,SHAPES['REST'],'REST')
        self.assertGreater(geometry(sc['profiles']['dadi'],b)['hip_y']-geometry(sc['profiles']['dadi'],a)['hip_y'],50)
        for side in (-1,1):self.assertEqual(a['legs'][side]['target_world'],b['legs'][side]['target_world'])
    def test_prop_attachment(self):
        sc=self.cfg['scenes'][4];d=ActionDirector(sc,[],self.cfg['characters'],108);p=sc['studio_prop']
        for key in ('pickup','release'):
            s=d.sample('meera',p[key],0,SHAPES['REST'],'REST');im=Image.new('RGB',(360,640))
            hand,_,_,_=paint(im,sc['profiles']['meera'],s);self.assertLess(math.dist(hand,p['point']),.1)
        self.assertIsNone(prop_owned(sc,.1));self.assertEqual(prop_owned(sc,3),'meera');self.assertIsNone(prop_owned(sc,7))
    def test_script_compile(self):
        raw,cat=parse_script('शीर्षक: कहानी\nस्थान: बगीचा\nतारा [खुश]: नमस्ते!\nआवाज़: तारा, female\nक्रिया: तारा, wave, 0.2, 2.0')
        self.assertEqual(raw['scenes'][0]['location'],'garden');self.assertEqual(raw['scenes'][0]['cast'][0]['emotion'],'happy')
        self.assertEqual(raw['scenes'][0]['cast'][0]['actions'][0]['kind'],'wave')
        self.assertEqual(raw['voices'][raw['scenes'][0]['cast'][0]['character']],'female')
    def test_wrong_audio_rejected(self):
        raw,_=parse_script('तारा: बिल्कुल नया वाक्य।')
        with self.assertRaises(ValueError):cache_alignment(raw,read_json(ROOT/'character-engine/demo-alignment.json'))
    def test_cached_text(self):
        raw,_=parse_script('तारा: डरो मत। मैं तुम्हारे साथ चलूँगी।')
        a=cache_alignment(raw,read_json(ROOT/'character-engine/demo-alignment.json'))
        self.assertEqual(a['cues'][0]['text'],raw['scenes'][0]['dialogue'][0]['text'])
    def test_overlap_rejected(self):
        sc=copy.deepcopy(self.raw['scenes'][0]);sc['cast'][0]['actions'].append({'kind':'wave','from':1,'to':3})
        with self.assertRaises(ValueError):validate_actions(sc)
if __name__=='__main__':unittest.main()
