import unittest,json,sys
from pathlib import Path
from refine import DIRECTION,validate_prompt,screen,rank,ROOT
class RefinementTests(unittest.TestCase):
    def test_punctuation_only(self):
        p=json.loads((ROOT/'voice-assets/lost-lantern/voice-pack.json').read_text())
        byid={r['id']:r['text'] for r in p['takes']}
        for cid,d in DIRECTION.items():
            for x in ('text','retry'):validate_prompt(byid[cid],d[x])
        with self.assertRaises(ValueError):validate_prompt('एक शब्द','दो शब्द')
    def test_screen(self):
        q={'technical_pass':True,'recognition':{'cer':.03,'wer':.1},'prosody':{'pitch_span_p90_p10_semitones':10.,'pitch_step_p50_semitones':.37,'active_rms_span_db':20,'active_fraction':.7},'attempt':1}
        q['gates'],q['engineering_loss']=screen(q,DIRECTION['01']);self.assertTrue(all(q['gates'].values()))
        bad={**q,'recognition':{'cer':.30,'wer':.5},'attempt':2};bad['gates'],bad['engineering_loss']=screen(bad,DIRECTION['01'])
        self.assertFalse(bad['gates']['recognition']);self.assertLess(rank(q),rank(bad))
