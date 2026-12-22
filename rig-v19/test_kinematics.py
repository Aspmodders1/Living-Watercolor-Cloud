import unittest,math,json
import numpy as np
import kinematics as k
from speech import Speech
class RigTests(unittest.TestCase):
    def verify(self,p):
        self.assertEqual(set(p),set(k.REST))
        for n,(a,b) in p.items():
            self.assertTrue(np.all(np.isfinite([a,b])),n)
            if n in ('pelvis','spine','chest','neck','head'):continue
            actual=np.linalg.norm(b-a);rest=np.linalg.norm(k.REST[n][1]-k.REST[n][0])
            self.assertAlmostEqual(actual,rest,places=5,msg=n)
    def test_rest_47_bones(self):
        self.assertEqual(len(k.REST),47);self.assertEqual(len(k.parent_map()),47);self.verify(k.REST)
    def test_walk_run_no_bone_stretch(self):
        for run in (False,True):
            last=None;lastp=None
            for t in np.arange(0,2.5,1/120):
                p,o,st=k.locomotion(t,run);self.verify(p)
                for side,s in st.items():
                    if s['planted']:
                        self.assertLess(np.linalg.norm(s['ankle']-s['foot_target']),.002)
                        if last and last[side]['planted']:self.assertLess(np.linalg.norm(s['foot_target']-last[side]['foot_target']),1e-7)
                if lastp:
                    self.assertLess(max(np.linalg.norm(p[n][0]-lastp[n][0]) for n in p),.050)
                last=st;lastp=p
    def test_sit_stand_foot_contact(self):
        for stand in (False,True):
            initial=None
            for t in np.linspace(0,2,81):
                p,o,s=k.sit(t,stand=stand);self.verify(p)
                for d in s.values():self.assertLess(np.linalg.norm(d['ankle']-d['foot_target']),.002)
                if initial is None:initial=p['pelvis'][0][2]
            self.assertAlmostEqual(abs(initial-p['pelvis'][0][2]),.355,places=5)
    def test_turn_planted_feet(self):
        for t in np.linspace(0,2,80):
            p,o,s=k.turn(t);self.verify(p)
            for d in s.values():
                if d['planted']:self.assertLess(np.linalg.norm(d['ankle']-d['foot_target']),.002)
    def test_turn_foot_roll_and_planted_orientation(self):
        for angle in (math.pi,-math.pi,math.pi/2):
            prev=None
            for t in np.linspace(0,2,241):
                p,o,st=k.turn(t,angle=angle)
                for side in ('L','R'):
                    name='foot.'+side
                    matrix=o[name]
                    np.testing.assert_allclose(matrix.T@matrix,np.eye(3),atol=1e-8)
                    self.assertAlmostEqual(np.linalg.det(matrix),1.,places=8)
                    np.testing.assert_allclose(p[name][1]-p[name][0],matrix@k.v(0,-.16,-.035),atol=1e-8)
                    if prev and st[side]['planted'] and prev[2][side]['planted']:
                        np.testing.assert_allclose(matrix,prev[1][name],atol=1e-8)
                        np.testing.assert_allclose(p[name][1],prev[0][name][1],atol=.002)
                prev=p,o,st
    def test_cup_exact_contact_and_rest(self):
        final=None;held_positions=[]
        for t in np.linspace(0,4,241):
            p,o,s,prop,held,c=k.cup(t);self.verify(p)
            if final is None:final=prop
            if held:
                held_positions.append(prop)
                self.assertLess(np.linalg.norm(s['R']['wrist']-s['R']['wrist_target']),.002)
                for f in k.FINGERS:
                    for i in range(1,4):
                        point=p[f'{f}.{i}.R'][1];rad=np.linalg.norm((point-prop)[:2])
                        self.assertGreater(rad,.061, f)
                        self.assertLess(rad,.080,f)
        self.assertLess(np.linalg.norm(final-prop),1e-6)
        self.assertGreater(max(p[2] for p in held_positions)-final[2],.20)
    def test_handshake_hug(self):
        for t in np.linspace(0,2.6,64):
            qs,point,u=k.handshake(t)
            for q in qs:self.verify(q[0])
            if u>.999:
                for q in qs:self.assertAlmostEqual(np.linalg.norm(q[0]['hand.R'][0]-point),.082,places=3)
        for t in np.linspace(0,3,81):
            qs,u=k.hug(t)
            for p,o,s in qs:
                self.verify(p)
                for d in s.values():self.assertLess(np.linalg.norm(d['ankle']-d['foot_target']),.002)
    def test_hindi_sample_clock(self):
        s=Speech();self.assertEqual(s.samples,46560)
        self.assertEqual(s.frame(-1)[5],'REST');self.assertEqual(s.frame(2.)[5],'REST')
        vs={s.frame(i/120)[5] for i in range(round(s.seconds*120))}
        self.assertGreater(len(vs),8)
        for t in np.arange(0,s.seconds,1/120):
            shape,closure,teeth,tongue,*_=s.frame(t)
            self.assertTrue(all(0<=x<=1 for x in [*shape,closure,teeth,tongue]))
if __name__=='__main__':unittest.main(verbosity=2)

