import json,math,sys,unittest
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2')]
from motion import Gait,Director,ik,EMOTIONS,rotate,pulse
from visemes import SHAPES
from actor import paint
from pipeline import transition
import numpy as np
class PerformanceTests(unittest.TestCase):
 def setUp(self):
    self.story=json.loads((ROOT/'v2/story.json').read_text());self.sc=self.story['scenes'][1]
 def test_fixed_link_lengths(self):
    for p in [(10,120),(-30,90),(0,0),(300,30)]:
        k,e=ik((0,0),p,64,61)
        self.assertAlmostEqual(math.dist((0,0),k),64,places=5)
        self.assertAlmostEqual(math.dist(k,e),61,places=5)
 def test_foot_plants_and_reach_all_actual_scenes(self):
    for sc in self.story['scenes']:
      for a in sc['cast']:
        g=Gait(a,sc['duration']);prev=None
        for i in range(sc['duration']*120+1):
            st=g.sample(i/120)
            for side,leg in st['legs'].items():
                self.assertLess(leg['reach_error'],1e-4)
                self.assertAlmostEqual(math.dist(leg['hip'],leg['knee']),64,places=5)
                self.assertAlmostEqual(math.dist(leg['knee'],leg['ankle']),61,places=5)
                if prev and leg['planted'] and prev['legs'][side]['planted'] and leg['target_world']==prev['legs'][side]['target_world']:
                    self.assertLess(math.dist(leg['world'],prev['legs'][side]['world']),1e-4)
            prev=st
        for side in (-1,1):
            self.assertTrue(st['legs'][side]['planted'])
            self.assertLess(math.dist(st['legs'][side]['world'],g.contact(side,1 if g.moving else 0)),1e-4)
 def test_rest_knees_do_not_cross(self):
    g=Gait(self.sc['cast'][0],10);s=g.sample(5)
    self.assertLess(s['legs'][-1]['knee'][0],s['legs'][1]['knee'][0])
 def test_jaw_and_closure(self):
    d=Director(self.sc,[],self.story['characters'],108)
    for p in ('MBP','REST'):
        self.assertLess(d.sample('meera',1,24000,SHAPES[p],p)['jaw'],.12)
    self.assertGreater(d.sample('meera',1,24000,SHAPES['AA'],'AA')['jaw'],3.5)
 def test_listener_gaze_and_gesture_are_independent(self):
    d=Director(self.sc,[{'character':'aarav','local_start':3,'local_end':5,'gesture':'chest','energy':np.ones(200)}],self.story['characters'],108)
    a=d.sample('aarav',4,96000,SHAPES['AA'],'AA')
    b=d.sample('meera',4,96000,SHAPES['REST'],'REST')
    self.assertGreater(abs(a['gesture'][1]),30);self.assertEqual(b['gesture'],(0,0))
    self.assertGreater(b['reaction'],.9);self.assertGreater(b['gaze'][0],.9)
 def test_blink_smooth_and_seeded(self):
    d=Director(self.sc,[],self.story['characters'],108);a=d.blinks['meera'];b=Director(self.sc,[],self.story['characters'],108).blinks['meera']
    self.assertEqual(a,b);self.assertGreaterEqual(len(a),2)
    t,span=a[0];self.assertEqual(d.sample('meera',t,0,SHAPES['REST'],'REST')['blink'],0)
    self.assertAlmostEqual(d.sample('meera',t+span/2,0,SHAPES['REST'],'REST')['blink'],1)
 def test_emotion_geometry(self):
    d=Director(self.sc,[],self.story['characters'],108,{'meera':{'emotions':[{'from':1,'to':5,'emotion':'cry'}]}})
    self.assertAlmostEqual(d.sample('meera',3,0,SHAPES['REST'],'REST')['emotion'][5],1)
    self.assertEqual(d.sample('meera',6,0,SHAPES['REST'],'REST')['emotion'][5],EMOTIONS['kind'][5])
 def test_visual_draw_differs_for_jaw(self):
    d=Director(self.sc,[],self.story['characters'],108);ims=[]
    for p in ('REST','AA'):
        im=Image.new('RGB',(540,960),(220,200,170));s=d.sample('meera',3,0,SHAPES[p],p)
        paint(im,self.story['characters']['meera'],s,108,True);ims.append(np.asarray(im).astype(int))
    self.assertGreater(np.sum(abs(ims[0]-ims[1])),1000)
 def test_transitions_endpoints(self):
    a=Image.new('RGB',(64,64),(40,50,60));b=Image.new('RGB',(64,64),(220,210,200));g=np.zeros((64,64))
    for style in ('water-bleed','charcoal-wipe','wind-sweep'):
        self.assertTrue(np.array_equal(np.asarray(transition(a,b,0,style,g)),np.asarray(a)))
        self.assertTrue(np.array_equal(np.asarray(transition(a,b,1,style,g)),np.asarray(b)))
        self.assertFalse(np.array_equal(np.asarray(transition(a,b,.5,style,g)),np.asarray(a)))
if __name__=='__main__':unittest.main()
