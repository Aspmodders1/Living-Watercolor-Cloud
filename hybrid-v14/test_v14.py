"""Physical and regression checks for the focused V14 motion pass."""
import unittest, numpy as np
from render_v14 import *
class TestV14(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.engine=Engine()
    def test_contact_and_reach(self):
        w=self.engine.side;maxerr=0;last={}
        for i in range(121):
            p,world,bob,tor,ha,hb,fa,fb,pa,pb,ca,cb=w.geometry(i/60)
            for name,hip,heel,pitch,l,contact in [('far',ha,fa,pa,w.far,ca),('near',hb,fb,pb,w.near,cb)]:
                ankle=heel+rot(pitch)@l.rel_ankle
                self.assertLessEqual(np.linalg.norm(ankle-hip),l.l1+l.l2+.001)
                toe=heel+rot(pitch)@vec([l.span,0])
                if contact:
                    pivot=heel if pitch<=0 else toe
                    self.assertAlmostEqual(pivot[1],w.floor,places=6)
                    k=(name,pitch>0)
                    if k in last and last[k][0]==i-1:
                        maxerr=max(maxerr,abs(pivot[0]+world-last[k][1]))
                    last[k]=(i,pivot[0]+world)
        self.assertLess(maxerr,.001)
    def test_shoes_and_hands_rigid(self):
        side=self.engine.side
        for t in [0,.12,.24,.36,.48,.62,.80,1.0]:
            _,st=side.pose(t)
            for k in ['near_leg','far_leg']:
                self.assertEqual(st[k]['shoe_scale'],1)
                self.assertLess(st[k]['reach_error'],.001)
    def test_cup_ownership_and_contact(self):
        r=self.engine.cup
        prev=None;switches=[]
        for t in [0,.78,.92,.939,.94,.941,1.35,1.8,2.16,2.58,3.15,3.55,3.92,4.35,4.649,4.65,4.651,4.85,5.8]:
            _,st=r.pose(t)
            self.assertEqual(st['cup_count'],1);self.assertEqual(st['hand_scale'],1.)
            self.assertTrue(st['table_static']);self.assertLess(st['reach_error'],.001)
            if prev and prev['owner']!=st['owner']:
                switches.append(np.linalg.norm(vec(prev['cup_center'])-st['cup_center']))
            prev=st
        self.assertEqual(len(switches),2);self.assertLess(max(switches),.15)
    def test_approved_face_unchanged(self):
        original=old.Engine()
        for t in [21.4,21.62,22.16,22.71]:
            a,_=self.engine.frame(t);b,_=original.frame(t)
            self.assertEqual(a.tobytes(),b.tobytes())
        np.testing.assert_array_equal(self.engine.speech.pcm,original.speech.pcm)
if __name__=='__main__':unittest.main(verbosity=2)
