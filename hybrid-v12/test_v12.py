from render_v12 import *
import unittest
class V12Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.e=Engine()
    def test_assets(self):
        for n,count in [('views',8),('pair',4),('prop',4),('hands',4),('emotions',4),('side',8)]:
            images=getattr(self.e,n)
            self.assertEqual(len(images),count);self.assertEqual(len(set(hashlib.sha256(im.tobytes()).hexdigest() for im in images)),count)
            for im in images:self.assertIsNotNone(im.getchannel('A').getbbox())
    def test_phones(self):
        s=self.e.speech
        self.assertEqual(s.total,46560);self.assertEqual(len(ART),21)
        self.assertEqual(ART['MBP'],0);self.assertEqual(ART['REST'],0)
        seen=set()
        for seg in s.track.seg:
            n=(seg['start_sample']+seg['end_sample'])//2
            st=s.sample(SPEECH_START+n/SR)
            self.assertEqual(st['phone'],seg['phone'])
            self.assertEqual(st['art'],ART[classify(seg['phone'])]);seen.add(st['art'])
            self.assertAlmostEqual(sum(w for _,w in st['weights']),1)
        self.assertGreaterEqual(len(seen),5)
        self.assertEqual(s.sample(SPEECH_START+.02)['art'],0)
        self.assertEqual(s.sample(SPEECH_START+2.1)['art'],0)
        self.assertEqual(len(set(hashlib.sha256(im.tobytes()).hexdigest() for im in s.keys)),8)
        # Identity outside the registered mouth patch must be pixel-identical.
        for im in s.keys:
            self.assertEqual(im.crop((0,0,im.width,125)).tobytes(),s.base.crop((0,0,im.width,125)).tobytes())
    def test_coverage(self):
        states=[state_at(i/FPS) for i in range(round(DURATION*FPS))]
        self.assertEqual({s['scene'] for s in states},{x[0] for x in SHOT_LIST})
        self.assertEqual({s['view'] for s in states if 'view' in s},{'front','rear','side'})
        self.assertEqual([state_at(4.6+i)['interaction'] for i in range(4)],PAIR_STATES)
        self.assertEqual([state_at(8.6+i)['owner'] for i in range(4)],OWNERS)
        self.assertEqual([state_at(12.6+.5*i)['hand'] for i in range(4)],HAND_STATES)
        self.assertEqual([state_at(14.6+i)['emotion'] for i in range(4)],EMOTIONS)
    def test_frame_and_effects(self):
        for t in [.23,1.82,3.8,5.13,6.8,9.9,12.85,14.8,15.8,16.8,17.8,19.07,19.6]:
            im,st=self.e.frame(t)
            self.assertEqual(im.size,(720,1280));self.assertEqual(im.mode,'RGB')
            self.assertGreaterEqual(st['camera_zoom'],1);self.assertLess(st['camera_zoom'],1.1)
        im=self.e.views[0];warped=secondary(im,.67)
        self.assertEqual(im.size,warped.size)
        self.assertEqual(im.crop((0,im.height-1,im.width,im.height)).getchannel('A').getbbox(),warped.crop((0,im.height-1,im.width,im.height)).getchannel('A').getbbox())
    def test_inbetween_endpoints(self):
        a=self.e.hand_inbetween(0,1,0);b=self.e.hand_inbetween(0,1,8);mid=self.e.hand_inbetween(0,1,4)
        self.assertNotEqual(a.tobytes(),b.tobytes());self.assertNotEqual(a.tobytes(),mid.tobytes())
        for kind in ('pair','prop'):
            a=self.e.action_inbetween(kind,0 if kind=='pair' else 1,1 if kind=='pair' else 2,5)
            self.assertIsNotNone(a.getchannel('A').getbbox())
    def test_reusable_plan(self):
        from plan_renderer import load_plan
        shots=load_plan(ROOT/'example-plan.json')
        self.assertEqual([s.scene for s in shots],['pair','emotion','speech','prop'])
        self.assertEqual(shots[0].frames,60)
        self.assertEqual(shots[2].speech.total,46560)
        self.assertEqual(shots[-1].offset,sum(s.frames for s in shots[:-1]))
        self.assertEqual(shots[2].frames,math.ceil((46560/SR+.35)*FPS))
if __name__=='__main__':unittest.main(verbosity=2)
