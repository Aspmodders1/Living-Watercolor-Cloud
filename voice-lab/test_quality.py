import unittest,tempfile
from pathlib import Path
import numpy as np
from quality import wav_save,wav_read,master,metrics,cer
class TestVoiceLab(unittest.TestCase):
    def test_wave_and_master(self):
        with tempfile.TemporaryDirectory() as d:
            r,p=Path(d)/'raw.wav',Path(d)/'clip.wav';sr=24000
            t=np.arange(sr*2)/sr
            x=np.concatenate([np.zeros(sr//2),.1*np.sin(t*2*np.pi*180),np.zeros(sr//2)])
            wav_save(r,x,sr);m=master(r,p)
            self.assertTrue(m['technical_pass']);self.assertLess(m['duration_s'],3);self.assertEqual(m['clipped_samples'],0)
    def test_cer(self):
        self.assertEqual(cer('डरो मत।','डरो मत!'),0)
        self.assertGreater(cer('डरो मत।','इधर आओ!'),0)
if __name__=='__main__':unittest.main()
