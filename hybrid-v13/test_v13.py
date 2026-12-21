from render_v13 import *
import unittest
class V13Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.e=Engine()
    def test_walk_inbetween(self):
        for n in ['front','rear']:
            poses=[self.e.gait.pose(n,i/FPS) for i in range(13)]
            self.assertEqual(len({p[0].tobytes() for p in poses}),len(poses))
            self.assertTrue(all(0<=p[4]['inbetween']<=1 for p in poses))
        # No position-step jumps from discrete drawings in either side cycle.
        side=self.e.side;st=[side.pose(i/FPS)[1] for i in range(61)]
        delta=np.diff([p['world_distance'] for p in st])
        self.assertLess(float(np.ptp(delta)),1e-8)
    def test_ground_contact(self):
        side=self.e.side;poses=[side.pose(i/FPS)[1] for i in range(61)]
        errors=[]
        for a,b in zip(poses,poses[1:]):
            for l in ('near_leg','far_leg'):
                if a[l]['contact'] and b[l]['contact']:
                    errors.append(abs(a[l]['ankle'][0]+a['world_distance']-b[l]['ankle'][0]-b['world_distance']))
        self.assertGreater(len(errors),40);self.assertLess(max(errors),1.5)
    def test_cup(self):
        r=self.e.cup
        ts=[r.pose(i/FPS)[1] for i in range(round(5.8*FPS))]
        assert all(s['cup_count']==1 and s['table_static'] for s in ts)
        pts=np.array([s['cup_center'] for s in ts]);d=np.linalg.norm(np.diff(pts,axis=0),axis=1)
        self.assertLess(float(max(d)),7)
        boundaries=[i for i in range(1,len(ts)) if ts[i]['owner']!=ts[i-1]['owner']]
        self.assertEqual(len(boundaries),2)
        self.assertLess(max(float(d[i-1]) for i in boundaries),.5)
        self.assertGreater(max(s['cup_tilt_degrees'] for s in ts),45)
        self.assertEqual(ts[0]['owner'],'table');self.assertEqual(ts[-1]['owner'],'table')
        self.assertLess(np.linalg.norm(pts[-1]-pts[0]),1e-6)
    def test_expression_and_alignment(self):
        s=self.e.speech
        indices=[]
        for seg in s.source.track.seg:
            n=(seg['start_sample']+seg['end_sample'])//2
            st=s.sample(SPEECH_START+n/SR)
            self.assertEqual(st['phone'],seg['phone']);self.assertEqual(st['art'],v12.ART[v12.classify(seg['phone'])])
            self.assertAlmostEqual(sum(w for _,w in st['weights']),1.)
            indices.append(st['art'])
        self.assertGreaterEqual(len(set(indices)),5)
        p1,a=s.portrait(SPEECH_START+.12);p2,b=s.portrait(SPEECH_START+.65)
        self.assertNotEqual(p1.crop((174,100,280,154)).tobytes(),p2.crop((174,100,280,154)).tobytes())
        self.assertGreater(b['brow_weight'],a['brow_weight'])
        _,c=s.portrait(SPEECH_START+1.01);self.assertGreater(c['blink'],.9)
    def test_audio(self):
        s=self.e.speech
        self.assertEqual(s.total,len(s.pcm))
        self.assertGreater(float(np.corrcoef(s.source.pcm,s.pcm)[0,1]),.98)
        self.assertLess(float(np.max(abs(np.diff(s.pcm)))),float(np.max(abs(np.diff(s.source.pcm)))))
        for seg in s.source.track.seg:
            if seg['phone']=='REST' and seg['end_sample']-seg['start_sample']>.08*SR:
                a=seg['start_sample']+round(.02*SR);b=seg['end_sample']-round(.02*SR)
                self.assertEqual(float(np.max(abs(s.pcm[a:b]))),0.)
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            bed=make_audio(Path(d)/'a.wav',s)
            start=round(SPEECH_START*SR);end=start+s.total
            self.assertTrue(np.allclose(bed[start:end],s.pcm))
            self.assertEqual(float(np.max(abs(bed[round(20.8*SR):start]))),0.)
            self.assertEqual(float(np.max(abs(bed[end:]))),0.)
    def test_render_coverage(self):
        for n,a,b in SHOTS:
            im,st=self.e.frame(a+(b-a)*.4)
            self.assertEqual(im.size,(W,H));self.assertEqual(st['scene'],n)
            self.assertEqual(im.mode,'RGB')
if __name__=='__main__':unittest.main(verbosity=2)
