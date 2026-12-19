import tempfile,unittest
from pathlib import Path
import numpy as np
from audition import natural_master,clean_frames,HEAD,AUDIO
from quality import wav_read
from prosody import measure
class Tests(unittest.TestCase):
    def test_constant_gain_and_pause(self):
        t=np.arange(24000)/24000
        sig=.1*np.sin(2*np.pi*210*t);x=np.r_[np.zeros(6000),sig,np.zeros(12000),sig*.4,np.zeros(6000)]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'audio.wav';q=natural_master(x,p)
            y,sr=wav_read(p);self.assertEqual(sr,24000); self.assertTrue(q['technical_pass'])
            self.assertGreater(measure(p)['internal_pause_total_s'],.45)
            i=np.nonzero(np.abs(y)>.0005)[0][0]
            ratio=np.std(y[i+2000:i+18000])/np.std(y[i+36000+2000:i+36000+18000])
            self.assertAlmostEqual(ratio,2.5,places=1)
    def test_marker_and_final_codec_frame(self):
        frame=[AUDIO+4096*j+9 for j in range(7)]
        frames,tail=clean_frames([HEAD]+frame*12+frame[:2])
        self.assertEqual(tail,2);self.assertEqual(len(frames[0]),12)
        with self.assertRaises(ValueError):clean_frames([HEAD]+frame*12+[99])
    def test_silence_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):natural_master(np.zeros(24000),Path(d)/'a.wav')
