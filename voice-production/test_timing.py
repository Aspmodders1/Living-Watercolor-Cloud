import unittest,sys
from pathlib import Path
from timing import schedule,RATE
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v2'))
from compile_story import compile_story
class TimingTests(unittest.TestCase):
    def setUp(self):self.s=compile_story(Path(__file__).resolve().parents[1]/'v2/story.json')
    def test_original_fit(self):
        r=schedule(self.s,[RATE]*11);self.assertEqual(r['duration_samples'],60*RATE)
        self.assertEqual(len(r['cues']),11)
    def test_overrun_preserved(self):
        r=schedule(self.s,[5*RATE]*11)
        self.assertGreater(r['duration_samples'],60*RATE)
        self.assertTrue(all(q['length_samples']==5*RATE for q in r['cues']))
        self.assertTrue(all(a['start_sample']+a['length_samples']<=b['start_sample'] for a,b in zip(r['cues'],r['cues'][1:])))
    def test_missing(self):
        with self.assertRaises(ValueError):schedule(self.s,[100])
if __name__=='__main__':unittest.main()
