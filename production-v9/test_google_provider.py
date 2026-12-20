import copy,sys,unittest,tempfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'production-v9'))
from google_provider import *
class Tests(unittest.TestCase):
    def setUp(self):
        self.raw,self.cat=parse_google_script((ROOT/'production-v9/demo-script.txt').read_text(),width=360)
    def test_cast(self):
        self.assertEqual(self.raw['google_cast'],{'__narrator__':'Charon','tara':'Kore','aarav':'Puck'})
    def test_distinct_named_voices(self):
        r,_=parse_google_script('वाचक: उसने कहा।\nतारा: हाँ।\nमीरा: ठीक है।')
        self.assertEqual(len(set(r['google_cast'].values())),3)
    def test_scene_time_of_day(self):
        self.assertEqual([s.get('time_of_day') for s in self.raw['scenes']],['night','night','night','morning'])
        with self.assertRaises(ValueError):parse_google_script('स्थान: कमरा\nसमय: invalid\nराम: हाँ।')
    def test_duplicate_voice(self):
        with self.assertRaises(ValueError):parse_google_script('गूगल-वाचक: Kore\nगूगल-आवाज़: तारा, Kore\nवाचक: उसने कहा।\nतारा: हाँ।')
    def test_cache_four(self):
        p=plan(self.raw,ROOT/'nonexistent-cache');self.assertEqual(sum(bool(h) for _,_,_,_,h in p),4)
        self.assertEqual(len(p),7)
    def test_role_emotion_voice_fingerprint(self):
        spec=next(s for _,_,s,_,_ in plan(self.raw,ROOT/'nonexistent-cache'))
        for k,value in [('role','character'),('emotion','happy'),('voice','Kore'),('text','नमस्ते'),('character','tara')]:
            other=copy.deepcopy(spec);other[k]=value;self.assertNotEqual(fingerprint(spec),fingerprint(other))
    def test_corrupt_cache_rejected(self):
        _,_,spec,key,hit=next(x for x in plan(self.raw,ROOT/'nonexistent-cache') if x[-1])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);shutil.copyfile(hit[0],p/(key+'.wav'));dump(p/(key+'.json'),hit[1])
            self.assertIsNotNone(read_cache(p,spec))
            with (p/(key+'.wav')).open('ab') as f:f.write(b'bad')
            self.assertIsNone(read_cache(p,spec))
    def test_no_quota_before_requested_cap(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as t:
            with self.assertRaisesRegex(ValueError,'exceed'):generate_alignment(self.raw,Path(t),{},cache_root=ROOT/'nonexistent-cache',max_new=0)
if __name__=='__main__':unittest.main()
