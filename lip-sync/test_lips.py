import unittest,sys
from pathlib import Path
import numpy as np
from PIL import Image
from align import greedy,forced_ctc,timed_phones,quiet_intervals,edit_rate,canonical_expected,adapt_conventions
from visemes import Track,SHAPES,classify,paint_mouth
from character import paint_actor
from story_render import Brush
from scene_bridge import SpeakerTimeline
class LipTests(unittest.TestCase):
    def test_ctc_repeat(self):
        z=np.full((8,4),-8.)
        for i,k in enumerate([0,1,1,0,1,0,2,0]):z[i,k]=-.01
        g=greedy(z,0);self.assertEqual([x['token_id'] for x in g],[1,1,2])
        f,c=forced_ctc(z,[1,1,2],0)
        self.assertEqual([x['token_id'] for x in f],[1,1,2]);self.assertLess(c,.1)
    def test_ctc_impossible(self):
        with self.assertRaises(ValueError):forced_ctc(np.zeros((2,3)),[1,1],0)
    def test_silence_and_clock(self):
        x=np.zeros(24000,dtype=np.float32);x[2400:8700]=.15*np.sin(np.arange(6300)*.05);x[14500:22000]=.15*np.sin(np.arange(7500)*.05)
        rows=[{'token_id':1,'start_frame':7,'end_frame':10,'confidence':.9},{'token_id':2,'start_frame':31,'end_frame':34,'confidence':.9}]
        seg,q=timed_phones(rows,{1:'m',2:'ɑː'},0,len(x),320,400,x)
        tr=Track(seg,len(x));self.assertEqual(tr.sample(11500)[1],'REST');self.assertEqual(tr.sample(4000)[1],'MBP');self.assertEqual(tr.sample(15000)[1],'AA');self.assertEqual(tr.sample(24000)[1],'REST')
        self.assertTrue(all(a['end_sample']==b['start_sample'] for a,b in zip(seg,seg[1:])))
    def test_shape_map(self):
        for phone,expected in [('m','MBP'),('pʰ','MBP'),('bʱ','MBP'),('f','FV'),('ɑː','AA'),('iː','EE'),('uː','OO'),('t̪ʰ','TDN'),('ɽ','RETRO'),('ɕ','SH'),('ɡ','KG'),('l','L'),('aːu','AU')]:
            self.assertEqual(classify(phone),expected)
        self.assertGreater(SHAPES['MBP'][-1],.95);self.assertGreater(SHAPES['AA'][1],SHAPES['MBP'][1]);self.assertGreater(SHAPES['OO'][2],SHAPES['EE'][2])
    def test_distinct_rendered_mouths(self):
        # Real pixel differences, not just distinct labels.
        imgs=[]
        for name in ('REST','MBP','AA','EE','OO','FV'):
            im=Image.new('RGB',(120,120),(209,157,126))
            b=Brush(im,123,lambda p:(p[0]+60,p[1]-35))
            paint_mouth(b,SHAPES[name])
            imgs.append(np.array(im))
        self.assertGreater(len({im.tobytes() for im in imgs}),4)
    def test_transition_and_closed_center(self):
        t=Track([{'phone':'ɑː','start_sample':0,'end_sample':2400},{'phone':'m','start_sample':2400,'end_sample':4800},{'phone':'u','start_sample':4800,'end_sample':7200}],7200)
        self.assertEqual(t.sample(3600)[2][-1],1.0)
        self.assertLess(max(abs(a-b) for a,b in zip(t.sample(2399)[2],t.sample(2400)[2])),.1)
        self.assertEqual(t.sample(7200)[1],'REST')

    def test_speaker_isolation(self):
        tr=SpeakerTimeline([{'character':'meera','start_sample':2400,'end_sample':4800,'segments':[{'phone':'ɑː','start_sample':0,'end_sample':2400}]},{'character':'aarav','start_sample':7200,'end_sample':9600,'segments':[{'phone':'m','start_sample':0,'end_sample':2400}]}])
        self.assertEqual(tr.sample('meera',3000)[1],'AA')
        self.assertEqual(tr.sample('aarav',3000)[1],'REST')
        self.assertEqual(tr.sample('meera',6000)[1],'REST')
        self.assertEqual(tr.sample('aarav',8000)[1],'MBP')
        self.assertEqual(tr.sample('meera',8000)[1],'REST')

    def test_hindi_normalisation(self):
        v={'ə','r','i','iː','uː','ⁿ','aːi','g','ɽ','t̪','eː'}
        r=canonical_expected('ʌ ɾ ɪ | ũ | ɡ r. t ẽː',v)
        self.assertEqual(r['expected'],['ə','r','i','uː','ⁿ','g','ɽ','t̪','eː','ⁿ'])
        self.assertEqual(r['coverage'],1.)
        a,changes,cost=adapt_conventions(['iː','r'],['i','ə','r'])
        self.assertEqual(a,['i','r']);self.assertEqual(len(changes),1)
