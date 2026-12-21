import unittest,json,hashlib
import numpy as np
from cast_v16 import *
from story_cast import PaintedCast as Old
class QA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.e=PaintedCast()
    def test_matte(self):
        qa=json.loads((ROOT/'assets/cast/matte-qa.json').read_text())
        self.assertEqual(len(qa),10)
        for k,v in qa.items():
            self.assertEqual(v['opaque_background_pixels'],0)
            self.assertGreater(v['translucent_pixels'],500)
            a=np.asarray(self.e.actors[k]);self.assertGreater((a[:,:,3]==0).sum(),300)
            # Original backdrop must not survive in opaque form.
            self.assertEqual(np.sum((a[:,:,:3].min(-1)>249)&(a[:,:,3]>250)),0)
    def test_face_keys(self):
        for k,f in self.e.faces.items():
            self.assertEqual(len(f.keys),4)
            closed=np.asarray(f.frame(SHAPES['MBP']));self.assertTrue(np.array_equal(closed,np.asarray(f.base)))
            aa=np.asarray(f.frame(SHAPES['AA']));oo=np.asarray(f.frame(SHAPES['OO']));ee=np.asarray(f.frame(SHAPES['EE']))
            self.assertTrue(np.array_equal(aa[:,:,3],closed[:,:,3]))
            self.assertTrue(np.array_equal(aa[:max(0,f.box[1])],closed[:max(0,f.box[1])]))
            for x,y in ((aa,oo),(aa,ee),(aa,closed)):
                self.assertGreater(np.abs(x.astype(float)-y).mean(),.15)
    def test_speech_clock(self):
        cue=json.loads((REPO/'hybrid-v12/assets/qa-dialogue-alignment.json').read_text())['cue']
        from story_cast import Track
        self.assertEqual(hashlib.sha256((REPO/'hybrid-v12/assets/qa-dialogue.wav').read_bytes()).hexdigest(),cue['source_sha256'])
        track=Track(cue['segments'],cue['samples']);self.assertGreater(len({tuple(track.sample(n)[2]) for n in range(0,cue['samples'],800)}),5)
    def test_continuous_sway(self):
        im=self.e.actors['young_woman'];a=np.array(breath(im,0));b=np.array(breath(im,1/30));self.assertLess(np.abs(a.astype(float)-b).mean(),1.5)
    def test_grounded_composition(self):
        for loc in old.LOCATIONS:
            sc={'location':loc,'cast':['a'],'shot':'wide'}
            im=self.e.frame(sc,{'cast':[{'id':'a','design':'young_woman'}]},.5)
            self.assertEqual((im.mode,im.size),('RGB',(W,H)))
    def test_cup_untouched(self):
        sc={'location':'courtyard','time':'day','cast':['a'],'shot':'wide','action':'cup'}
        plan={'cast':[{'id':'a','design':'original_hero'}]}
        a=self.e.frame(sc,plan,2.,duration=5.8);b=Old().frame(sc,plan,2.,duration=5.8)
        self.assertEqual(a.tobytes(),b.tobytes())
if __name__=='__main__':unittest.main(verbosity=2)
