import unittest,json,hashlib
import numpy as np
from cast_v17 import *
from face_v17 import weights
from story_cast import Track
class FaceQA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.e=PaintedCast()
    def test_whole_source_assets(self):
        self.assertEqual(len(self.e.faces),10)
        for f in self.e.faces.values():
            self.assertEqual(len(f.poses),4)
            self.assertEqual(f.flow.shape,(4,2,f.h,f.w))
            self.assertTrue(np.isfinite(f.flow).all())
            a=np.asarray(f.poses[0]);b=np.asarray(f.poses[1])
            # Every key changes areas beyond the lips (upper face, outline).
            self.assertGreater(np.abs(a[:80].astype(float)-b[:80]).mean(),.4)
    def test_actual_visemes(self):
        for f in self.e.faces.values():
            r=np.asarray(f.frame(SHAPES['MBP'],.4,'worried'))
            a=np.asarray(f.frame(SHAPES['AA'],.4,'worried'))
            o=np.asarray(f.frame(SHAPES['OO'],.4,'worried'))
            ee=np.asarray(f.frame(SHAPES['EE'],.4,'worried'))
            for x in (a,o,ee):
                self.assertGreater(np.abs(x.astype(float)-r).mean(),.35)
                self.assertGreater(np.abs(x[:80].astype(float)-r[:80]).mean(),.12)
                self.assertGreater(np.abs(x[:,:,3].astype(float)-r[:,:,3]).mean(),.1)
            self.assertGreater(np.abs(a.astype(float)-o).mean(),.5)
    def test_no_outside_eye_shear(self):
        f=self.e.faces['young_woman'];a=np.asarray(f.frame(SHAPES['REST'],.94,'worried'));b=np.asarray(f.frame(SHAPES['REST'],.99,'worried'))
        # The eyelid beat must not smear an entire vertical column of hair/neck.
        self.assertLess(np.abs(a[:38].astype(float)-b[:38]).mean(),5.)
        self.assertLess(np.abs(a[190:].astype(float)-b[190:]).mean(),5.)
    def test_weights(self):
        for s in SHAPES.values():
            w=weights(s);self.assertTrue((w>=0).all());self.assertAlmostEqual(float(w.sum()),1,places=5)
        self.assertEqual(weights(SHAPES['MBP'])[0],1.)
    def test_cup_exact(self):
        import cast_v16
        sc={'location':'courtyard','time':'day','cast':['a'],'shot':'wide','action':'cup'};plan={'cast':[{'id':'a','design':'original_hero'}]}
        a=self.e.frame(sc,plan,2.,duration=5.8);b=cast_v16.PaintedCast().frame(sc,plan,2.,duration=5.8);self.assertEqual(a.tobytes(),b.tobytes())
    def test_phoneme_clock(self):
        cue=json.loads((REPO/'hybrid-v12/assets/qa-dialogue-alignment.json').read_text())['cue']
        self.assertEqual(hashlib.sha256((REPO/'hybrid-v12/assets/qa-dialogue.wav').read_bytes()).hexdigest(),cue['source_sha256'])
        tr=Track(cue['segments'],cue['samples']);self.assertGreater(len({tuple(tr.sample(n)[2]) for n in range(0,cue['samples'],800)}),5)
if __name__=='__main__':unittest.main(verbosity=2)
