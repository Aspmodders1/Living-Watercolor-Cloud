import unittest
import numpy as np
from render_motion_test import load_asset
from expression_rig import *
class ExpressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.im=load_asset('articulated-character').convert('RGBA')
    def test_all_profiles(self):
        neutral=np.array(deform(self.im,PROFILES['neutral']).crop(BOX))
        for name,profile in PROFILES.items():
            a=deform(self.im,profile)
            self.assertEqual(a.size,self.im.size)
            if name!='neutral':
                self.assertGreater(np.abs(np.array(a.crop(BOX),dtype=float)-neutral).mean(),0.4)
            self.assertEqual(a.crop((0,0,436,85)).tobytes(),self.im.crop((0,0,436,85)).tobytes())
    def test_blink(self):
        a=np.array(deform(self.im,PROFILES['neutral'],0).crop((458,120,568,151)),dtype=float)
        b=np.array(deform(self.im,PROFILES['neutral'],1).crop((458,120,568,151)),dtype=float)
        self.assertGreater(abs(a-b).mean(),5)
    def test_transition(self):
        a=mix('neutral','happy',0);b=mix('neutral','happy',1)
        self.assertEqual(a,PROFILES['neutral']);self.assertEqual(b,PROFILES['happy'])
if __name__=='__main__':unittest.main()
