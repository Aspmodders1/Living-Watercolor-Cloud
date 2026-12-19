import unittest
import numpy as np
from generate import decode_frames, HEAD, STOP, AUDIO

class TestCodebook(unittest.TestCase):
    def test_frame_routing(self):
        tokens = [HEAD] + [AUDIO + k*4096+k for _ in range(12) for k in range(7)] + [STOP]
        a,b,c=decode_frames(tokens)
        self.assertEqual(a.tolist(),[0]*12)
        self.assertEqual(b.tolist(),[1,4]*12)
        self.assertEqual(c.tolist(),[2,3,5,6]*12)
    def test_reject_invalid_frame(self):
        with self.assertRaises(ValueError):
            decode_frames([HEAD]+[AUDIO-1]*84+[STOP])

if __name__=='__main__': unittest.main()
