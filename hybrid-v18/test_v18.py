import unittest,hashlib,json
import numpy as np
from PIL import Image
from cast_v18 import PaintedCast,SHAPES,REPO
from director import coverage,camera
from story_v18 import build_timeline,music_and_mix,subtitle_groups
from cinema_grade import grade
class QA(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.cast=PaintedCast()
 def test_emotion_independent_of_visemes(self):
    f=self.cast.faces['girl']
    happy=np.asarray(f.frame(SHAPES['REST'],.7,'happy',2.5,0,True),float)
    fear=np.asarray(f.frame(SHAPES['REST'],.7,'fear',2.5,0,True),float)
    self.assertGreater(np.abs(happy[60:115]-fear[60:115]).mean(),1.0)
    self.assertGreater(np.abs(happy[115:155]-fear[115:155]).mean(),.6)
    self.assertLess(np.abs(happy[205:]-fear[205:]).mean(),3.0)
 def test_visemes_with_emotion(self):
    f=self.cast.faces['mother']
    a=np.asarray(f.frame(SHAPES['AA'],.7,'fear',2.3),float);b=np.asarray(f.frame(SHAPES['MBP'],.7,'fear',2.3),float)
    self.assertGreater(np.abs(a-b).mean(),.4)
 def test_eyeline_bounded(self):
    f=self.cast.faces['girl'];a=np.asarray(f.frame(SHAPES['REST'],.7,'curious',2,-.6,True),float);b=np.asarray(f.frame(SHAPES['REST'],.7,'curious',2,.6,True),float)
    self.assertGreater(np.abs(a[80:105]-b[80:105]).mean(),.12)
    self.assertLess(np.abs(a[160:]-b[160:]).mean(),.02)
 def test_coverage(self):
    sc={'cast':['a','b'],'action':'talk'};q={'speaker':'a','emotion':'fear'}
    sh=coverage(sc,q,0,8,0)
    self.assertEqual(sh[0].start,0);self.assertEqual(sh[-1].end,8)
    self.assertTrue(all(a.end==b.start for a,b in zip(sh,sh[1:])))
    self.assertIn('reaction',[s.kind for s in sh]);self.assertTrue(all(1.12<=x.duration<=3.2 for x in sh))
    self.assertTrue(all(s.subject in sc['cast'] for s in sh))
    self.assertEqual(len(coverage({**sc,'action':'cup'},q,0,8,0)),1)
 def test_subpixel_camera_and_grade(self):
    im=Image.fromarray(np.random.default_rng(4).integers(0,255,(160,90,3),dtype=np.uint8))
    sh=coverage({'cast':['a'],'action':'talk'},{'speaker':'a','emotion':'fear'},0,2.4,0)[0]
    self.assertNotEqual(camera(im,.5,sh).tobytes(),camera(im,.533333,sh).tobytes())
    night=np.array(grade(im,'night'),float);day=np.array(grade(im,'day'),float)
    self.assertLess(night.mean(),day.mean());self.assertGreater(night[:,:,2].mean()/night[:,:,0].mean(),.8)
 def test_real_audio_and_caption(self):
    p=json.loads((REPO/'hybrid-v15/example-plan.json').read_text());a=json.loads((REPO/'hybrid-v12/assets/qa-dialogue-alignment.json').read_text())['cue'];a['file']='hybrid-v12/assets/qa-dialogue.wav'
    cues,s,f,voice=build_timeline(p,{'s1-1':a});mix,qa=music_and_mix(voice,cues)
    self.assertEqual(len(voice),f*800);self.assertEqual(mix.shape,(len(voice),2))
    self.assertGreater(qa['music_rms'],.008);self.assertLessEqual(qa['sample_peak'],.92)
    x=subtitle_groups(cues[0]);self.assertEqual(x[0][0],cues[0]['start']);self.assertEqual(x[-1][1],cues[0]['end'])
    # Uncertain phone alignment must not pass silently.
    with self.assertRaises(ValueError):build_timeline(p,{'s1-1':{**a,'review_required':True}})
 def test_original_action_regression(self):
    from cast_v17 import PaintedCast as Old
    from director import Shot
    sc={'location':'courtyard','time':'day','cast':['a'],'shot':'wide','action':'cup'}
    p={'cast':[{'id':'a','design':'original_hero'}]};s=Shot(0,5.8,'','action','calm',0,0)
    self.assertEqual(self.cast.shot(sc,p,s,2.,SHAPES['REST'],None).tobytes(),Old().frame(sc,p,2.,duration=5.8).tobytes())
if __name__=='__main__':unittest.main(verbosity=2)
