import unittest,math
import numpy as np
from acting_v22 import performance
from profile_v22 import profile_points,neck_points,eye_patch_points
class CinemaTests(unittest.TestCase):
    def test_head_profile_monotone_and_coherent(self):
        pts=np.array([[.1,0,z] for z in np.linspace(1.55,1.98,101)])
        out=profile_points(pts)
        self.assertTrue(np.all(np.diff(out[:,2])>0))
        self.assertTrue(np.all(out[:,0]<pts[:,0]))
        self.assertAlmostEqual(out[-1,2]-out[0,2],.43*.88)
        np.testing.assert_allclose(profile_points(pts[5]),out[5])
    def test_neck_base_unchanged_top_taper(self):
        pts=np.array([[.067,0,1.455],[.068,0,1.57]])
        a=neck_points(pts);np.testing.assert_allclose(a[0],pts[0])
        self.assertLess(a[1,0],pts[1,0]);self.assertEqual(a[1,2],pts[1,2])
    def test_performance_bounds_and_blinks(self):
        for action in ('face','speech'):
            rows=[performance(action,t,2.05) for t in np.linspace(0,2.05,2001)]
            self.assertTrue(all(abs(g[0])<=.01 and abs(g[1])<=.006 and abs(b[0])<=1 and 0<=b[1]<=1 and 0<=bl<=1 for g,b,bl in rows))
            self.assertGreater(max(bl for _,_,bl in rows),.999)
            self.assertEqual(rows[0][2],0.)
            self.assertEqual(rows[-1][2],0.)
    def test_iris_patch_follows_sclera_at_gaze_extremes(self):
        ec=np.array([.066,-.105,1.782]);a=np.linspace(0,2*math.pi,101)
        p=ec+np.stack([.014*np.cos(a),np.zeros_like(a),.014*np.sin(a)],axis=1)
        for gx,gz in [(0.,0.),(-.01,.006),(.01,-.006)]:
            q=eye_patch_points(p,ec,(gx,gz),.0009)
            q[:,1]+=.0009
            radius=(q-ec)/np.array([.036,.031,.024])
            np.testing.assert_allclose(np.sum(radius*radius,axis=1),1,atol=1e-6)
    def test_blinks_fit_real_cached_rest_intervals(self):
        from speech import Speech
        s=Speech()
        self.assertGreaterEqual(len(s.blink_centers()),1)
        for c in s.blink_centers():
            self.assertTrue(any(a+.06<=c-.055 and c+.09<=b+.06 for a,b in s.blink_windows))
            self.assertAlmostEqual(performance('speech',c,s.seconds+.1,s.blink_centers())[2],1)
    def test_no_phoneme_payload_and_fixations(self):
        g,b,bl=performance('speech',.1,2.)
        self.assertEqual(g,performance('speech',.4,2.)[0])
        self.assertEqual(len(b),2)
        self.assertEqual(performance('walk',.1,1.),((0.,0.),(0.,0.),0.))
if __name__=='__main__':unittest.main(verbosity=2)
