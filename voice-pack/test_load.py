import hashlib,json,tempfile,unittest,sys,wave
from pathlib import Path
from load import load_pack
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'voice-production'))
from timing import schedule
sys.path.insert(0,str(ROOT/'v2'))
from compile_story import compile_story

class PackTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.story=ROOT/'v2/story.json'
        clock=schedule(compile_story(self.story),[24000]*11)
        for q in clock['cues']:
            f=self.root/(q['id']+'.wav')
            with wave.open(str(f),'wb') as a:a.setparams((1,2,24000,0,'NONE','not compressed'));a.writeframes(b'\x00\x00'*24000)
            q.update(file=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
        self.pack={'format':'lwc-voice-pack-v1','source':'test-only synthetic PCM','story_source_sha256':hashlib.sha256(self.story.read_bytes()).hexdigest(),'automated_screen':'PASS','clock':clock}
        self.write()
    def tearDown(self):self.tmp.cleanup()
    def write(self):(self.root/'voice-pack.json').write_text(json.dumps(self.pack))
    def test_valid(self):self.assertEqual(len(load_pack(self.story,self.root)['cues']),11)
    def test_bad_hash(self):
        self.pack['clock']['cues'][0]['sha256']='bad';self.write()
        with self.assertRaises(ValueError):load_pack(self.story,self.root)
    def test_mismatch(self):
        self.pack['clock']['cues'][0]['text']='different';self.write()
        with self.assertRaises(ValueError):load_pack(self.story,self.root)
    def test_provisional_only(self):
        self.pack['automated_screen']='REVIEW_REQUIRED';self.write()
        with self.assertRaises(ValueError):load_pack(self.story,self.root)
        self.assertEqual(len(load_pack(self.story,self.root,allow_review=True)['cues']),11)
if __name__=='__main__':unittest.main()
