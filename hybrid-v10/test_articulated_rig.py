"""Deterministic pose QA. Geometry tests are not a human visual-quality rating."""
import json, math, unittest
from articulated_rig import *
def metrics():
    report={'frames_sampled':DURATION*FPS,'max_bone_length_error':0.,'max_ankle_target_error':0.,'max_planted_ankle_drift_per_frame':0.,'run_airborne_frames':0,'walk_airborne_frames':0}
    last=None
    for i in range(DURATION*FPS):
        p=pose((i+.5)/FPS)
        airborne=not any(l['contact'] for l in p['legs'])
        if p['shot']==1:report['run_airborne_frames']+=airborne
        if p['shot']==0:report['walk_airborne_frames']+=airborne
        for a in p['arms']:
            for x,y,L in [('shoulder','elbow',a['lengths'][0]),('elbow','wrist',a['lengths'][1])]:
                report['max_bone_length_error']=max(report['max_bone_length_error'],abs(norm(sub(a[x],a[y]))-L))
        for j,l in enumerate(p['legs']):
            report['max_ankle_target_error']=max(report['max_ankle_target_error'],norm(sub(l['target'],l['ankle'])))
            for x,y,L in [('hip','knee',l['lengths'][0]),('knee','ankle',l['lengths'][1])]:
                report['max_bone_length_error']=max(report['max_bone_length_error'],abs(norm(sub(l[x],l[y]))-L))
            if last and p['shot']==last['shot'] and l['contact'] and last['legs'][j]['contact']:
                report['max_planted_ankle_drift_per_frame']=max(report['max_planted_ankle_drift_per_frame'],norm(sub(l['ankle'],last['legs'][j]['ankle'])))
        last=p
    return report
class MotionQA(unittest.TestCase):
    def test_bones_and_contact(self):
        m=metrics()
        self.assertLess(m['max_bone_length_error'],1e-5)
        self.assertLess(m['max_ankle_target_error'],1e-5)
        self.assertLess(m['max_planted_ankle_drift_per_frame'],1e-5)
    def test_walk_and_run_airtime(self):
        m=metrics();self.assertEqual(m['walk_airborne_frames'],0);self.assertGreater(m['run_airborne_frames'],0)
    def test_sit_and_stand(self):
        self.assertGreater(pose(7.5)['root'][1]-pose(6.01)['root'][1],180)
        self.assertLess(abs(pose(8.99)['root'][1]-pose(6.01)['root'][1]),2)
    def test_wave(self):
        a=pose(10.4)['arms'][1];self.assertLess(a['wrist'][1],a['shoulder'][1]-50)
    def test_assets_and_render(self):
        r=Renderer()
        for t in (.41,3.43,7.25,10.4,14.75):
            f=r.frame(t);self.assertEqual(f.size,(W,H));self.assertEqual(f.mode,'RGB')
if __name__=='__main__':
    print(json.dumps(metrics(),indent=2))
    unittest.main()
