import copy,json,sys,unittest,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'storytelling-v8'),str(ROOT/'cinema-v7'),str(ROOT/'motion-v6'),str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab')]
from storytelling import parse_script,cues,role,NARRATOR
from speech_clock import schedule,proposed,validate_alignment
from voice_v8 import cache_alignment
from qa_storytelling import fixture,SOURCE
from story import compile_chapter,dump
from screenplay import parse_script as legacy
class StorytellingTests(unittest.TestCase):
    def parse(self,body):
        return parse_script(body)[0]
    def test_roles(self):
        p=self.parse('वाचक [रहस्य]: राम ने पूछा।\nराम [चिंतित]: कौन है?\nवाचक: वह रुक गया।')
        s=p['scenes'][0]
        self.assertEqual([role(q) for q in cues(s)],['narrator','character','narrator'])
        self.assertEqual(cues(s)[0]['emotion'],'suspense')
        self.assertNotIn(NARRATOR,[a['character'] for a in s['cast']])
    def test_narration_only(self):
        p=self.parse('स्थान: कमरा\nपात्र: राम\nकथावाचक: राम घर आया।')
        self.assertEqual(len(p['scenes'][0]['cast']),1)
        self.assertFalse(p['scenes'][0]['dialogue'])
        self.assertEqual(role(cues(p['scenes'][0])[0]),'narrator')
    def test_no_visible_actor(self):
        with self.assertRaises(ValueError):self.parse('वाचक: एक दिन।')
    def test_off(self):
        p=self.parse('वाचक: उसने कहा।\nराम: नमस्ते।\nवाचन: बंद')
        self.assertEqual([role(q) for q in cues(p['scenes'][0])],['character'])
    def test_auto_intro(self):
        p=self.parse('वाचन: संकेत\nराम: कौन है?\nसीता: मैं हूँ।')
        q=cues(p['scenes'][0]);self.assertTrue(q[0]['auto_intro'])
        self.assertEqual(q[0]['text'],'राम ने पूछा।')
        self.assertEqual([role(x) for x in q],['narrator','character','character'])
    def test_no_duplicate_intro(self):
        p=self.parse('वाचन: संकेत\nवाचक: राम ने कहा।\nराम: नमस्ते।')
        self.assertEqual(len(cues(p['scenes'][0])),2)
    def test_gender(self):
        p=self.parse('वाचक-आवाज़: महिला\nवाचक [भावुक]: वह लौटा।\nराम: माँ!')
        self.assertEqual(p['narrator']['gender'],'female')
        self.assertEqual(cues(p['scenes'][0])[0]['emotion'],'emotional')
    def test_conflicting_settings(self):
        for text in ['वाचन: चालू\nवाचन: बंद','वाचक-आवाज़: महिला\nवाचक-आवाज़: पुरुष']:
            with self.subTest(text=text),self.assertRaises(ValueError):self.parse(text+'\nराम: हाँ।')
    def test_invalid_pause(self):
        for n in ('-1','4','nan','inf'):
            with self.subTest(n=n),self.assertRaises(ValueError):self.parse('विराम: '+n+'\nराम: हाँ।')
    def test_exact_text_pause(self):
        p=self.parse('वाचक: राम की आँखें भर आईं...\nविराम: .6\nराम: माँ, मैं लौट आया!')
        q=cues(p['scenes'][0])
        self.assertEqual(q[0]['text'],'राम की आँखें भर आईं...')
        self.assertEqual(q[1]['pause_before'],.6)
        self.assertAlmostEqual(q[1]['at']-q[0]['at']-q[0]['max'],.83,places=2)
    def test_cache_rejects_character_as_narrator(self):
        raw=self.parse('पात्र: राम\nवाचक: '+SOURCE['cues'][0]['text'])
        with self.assertRaisesRegex(ValueError,'Missing exact cached'):cache_alignment(raw,SOURCE)
    def test_cache_requires_emotion_and_gender(self):
        raw,cat,al=fixture()
        self.assertEqual(len(cache_alignment(raw,al)['cues']),5)
        raw['narrator']['gender']='male'
        with self.assertRaises(ValueError):cache_alignment(raw,al)
    def test_alignment_exact_order(self):
        raw,_,al=fixture();validate_alignment(raw,al)
        wrong=copy.deepcopy(al);wrong['cues'].reverse()
        with self.assertRaises(ValueError):validate_alignment(raw,wrong)
    def test_real_sample_clock(self):
        raw,cat,al=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'catalog.json';dump(f,cat)
            cfg,b=compile_chapter(raw,raw['scenes'],f)
            rows,total,report=schedule(cfg,al,b,True)
            self.assertEqual(report['overlap_samples'],0)
            self.assertEqual(report['narration_cues'],3)
            self.assertEqual(report['dialogue_cues'],2)
            self.assertEqual(rows[2]['start_sample']-rows[1]['end_sample'],19920)
            self.assertEqual(cfg['scenes'][1]['rows'],[])
            self.assertEqual(len(cfg['scenes'][1]['speech_rows']),1)
    def test_legacy(self):
        s='शीर्षक: कहानी\nस्थान: बगीचा\nतारा [दयालु]: नमस्ते।'
        self.assertEqual(parse_script(s),legacy(s))
if __name__=='__main__':unittest.main()
