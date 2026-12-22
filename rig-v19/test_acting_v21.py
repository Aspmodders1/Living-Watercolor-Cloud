import unittest,math
import numpy as np
from acting_v21 import curve,reaction,speech_act,secondary_motion,EMOTIONS

class ActingQA(unittest.TestCase):
    def test_curve_endpoints_and_smoothness(self):
        keys=[(0.,(0.,)),(.5,(1.,)),(1.,(.3,))]
        self.assertEqual(curve(keys,-1),(0.,))
        self.assertEqual(curve(keys,2),(.3,))
        self.assertEqual(curve(keys,.5),(1.,))
        for t in (0.,.5,1.):
            self.assertLess(abs(curve(keys,t+1e-3)[0]-curve(keys,t-1e-3)[0]),1e-5)
    def test_reaction_is_bounded_single_inhale(self):
        vals=[reaction(i/120,3.) for i in range(361)]
        a=np.array([x[0] for x in vals])
        mouth=np.array([x[1] for x in vals])
        gaze=np.array([x[2] for x in vals])
        self.assertTrue(np.all((a>=0)&(a<=1)))
        self.assertLessEqual(mouth[:,0].max(),.20)
        self.assertTrue(np.all(np.abs(gaze[:,0])<=.00501))
        self.assertLess(np.abs(np.diff(a,axis=0)).max(),.02)
        self.assertEqual(np.count_nonzero(np.diff(np.sign(np.diff(mouth[:,0])))<0),1)
    def test_speech_channels_bounded_and_no_phoneme_payload(self):
        for t in np.linspace(-.06,2.1,250):
            e,g=speech_act(float(t),2.04)
            self.assertEqual(len(e),5)
            self.assertEqual(len(g),2)
            self.assertTrue(all(0<=x<=1 for x in e))
            self.assertTrue(all(abs(x)<=.006 for x in g))
    def test_secondary_motion_bounded_continuous(self):
        for action in ('walk','run','turn','hug','cup','speech','face'):
            a=np.array([secondary_motion(action,i/120) for i in range(240)])
            self.assertTrue(np.all(np.abs(a)<=1))
            self.assertLess(np.abs(np.diff(a,axis=0)).max(),.08)
        self.assertLessEqual(max(abs(x) for x in secondary_motion('speech',.2)),.1)

if __name__=='__main__':unittest.main(verbosity=2)
