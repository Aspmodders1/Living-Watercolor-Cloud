import sys,unittest
from pathlib import Path
import numpy as np
from edit_clock import *
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"rig-v19"))
from speech import Speech

class EditClockQA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.cue=Speech()

    def plan(self,length):
        return {"shots":[{"action":"walk","seconds":.37},
            {"action":"cup","seconds":.43,"transition":"paper-dissolve"},
            {"action":"speech","seconds":length,"transition":"paper-dissolve"},
            {"action":"face","seconds":.25,"transition":"paper-dissolve"}]}

    def test_real_hindi_cue_exact_24_30_60(self):
        for fps in (24,30,60):
            shots=compile_plan(self.plan(self.cue.seconds+.10),fps,self.cue.samples)
            out=render_audio(shots,fps,self.cue.pcm)
            results=report(shots,fps,self.cue.pcm,out)
            self.assertTrue(all(results["checks"].values()))
            self.assertEqual(shots[1].transition,"paper-dissolve")
            self.assertEqual(shots[2].transition,"cut")
            self.assertEqual(shots[3].transition,"cut")
            plan=normalized_plan({},shots,fps)
            for row,s in zip(plan["shots"],shots):
                self.assertEqual(round(row["seconds"]*fps),s.frames)
            print(f"{fps}fps: {results['frames']} frames, {results['audio_samples']} samples, cue {results['cue_start_sample']}..{results['cue_end_sample']} (bit exact)")
    def test_v19_lip_clock_matches_audio(self):
        for fps in (24,30,60):
            shots=compile_plan(self.plan(self.cue.seconds+.10),fps,self.cue.samples)
            shot=shots[2];spf=RATE//fps
            for j in range(shot.frames):
                n=(shot.first_frame+j)*spf-shot.cue_start
                self.assertEqual(self.cue.frame(j/fps-.06)[-2:],self.cue.track.sample(n)[:2])
    def test_reject_truncated_dialogue(self):
        with self.assertRaises(ValueError):
            compile_plan(self.plan(.9),30,self.cue.samples)
    def test_boundary_ramp_preserves_hot_source(self):
        src=np.full(24000,20000,dtype="<i2");src[-1]=-24000
        shots=compile_plan(self.plan(1.1),30,len(src))
        pcm=render_audio(shots,30,src)
        qa=report(shots,30,src,pcm)
        self.assertTrue(all(qa["checks"].values()))
    def test_pixel_exact_transition_endpoints(self):
        a=np.zeros((5,7,3),dtype=np.uint8)
        b=np.full_like(a,255)
        for frames in (3,7,15):
            seq=[paper_transition(a,b,i,frames) for i in range(frames)]
            self.assertTrue(np.array_equal(a,seq[0]))
            self.assertTrue(np.array_equal(b,seq[-1]))
            self.assertTrue(np.all(seq[frames//2]>=a))
            self.assertTrue(all(x.shape==a.shape and x.dtype==a.dtype for x in seq))
    def test_pigment_quiet_only_and_outgoing_motion_count(self):
        for fps in (24,30,60):
            plan=self.plan(self.cue.seconds+.10)
            for row in plan["shots"][1:]:row["transition"]="pigment-dissolve"
            shots=compile_plan(plan,fps,self.cue.samples)
            self.assertGreaterEqual(shots[1].transition_frames,3)
            self.assertEqual(shots[1].transition,"pigment-dissolve")
            self.assertEqual(shots[2].transition,"cut")
            self.assertEqual(shots[3].transition,"cut")
            rows=normalized_plan(plan,shots,fps)["shots"]
            self.assertEqual(rows[1]["outgoing_transition_frames"],shots[1].transition_frames)
            self.assertNotIn("outgoing_transition_frames",rows[2])
    def test_pigment_monotonic_exact_and_no_flash(self):
        old=np.broadcast_to(np.array([30,60,90],np.uint8),(21,37,3)).copy()
        new=np.broadcast_to(np.array([100,140,170],np.uint8),(21,37,3)).copy()
        for count in (7,15,21):
            result=np.stack([pigment_transition(old,new,i,count) for i in range(count)])
            np.testing.assert_array_equal(result[0],old)
            np.testing.assert_array_equal(result[-1],new)
            self.assertTrue(np.all(np.diff(result.astype(np.int16),axis=0)>=0))
            self.assertTrue(np.all(result>=old) and np.all(result<=new))
            for i in (0,count//2,count-1):np.testing.assert_array_equal(pigment_transition(old,old,i,count),old)
    def test_pigment_localizes_overlap(self):
        old=np.zeros((240,135,3),np.uint8);new=np.full_like(old,255)
        midpoint=pigment_transition(old,new,10,21)[:,:,0]
        overlap=np.mean((midpoint>0)&(midpoint<255))
        self.assertLess(overlap,1/3)
        self.assertGreater(np.mean(midpoint==0),.25)
        self.assertGreater(np.mean(midpoint==255),.25)
    def test_invalid_plan(self):
        with self.assertRaises(ValueError):compile_plan(self.plan(2.1),25,self.cue.samples)
        p=self.plan(2.1);p["shots"][1]["transition"]="bogus"
        with self.assertRaises(ValueError):compile_plan(p,30,self.cue.samples)
if __name__=="__main__":unittest.main(verbosity=2)
