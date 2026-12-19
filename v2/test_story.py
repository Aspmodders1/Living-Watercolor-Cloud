import copy,json,tempfile,unittest
from pathlib import Path
from compile_story import compile_story
from story_render import pose
ROOT=Path(__file__).resolve().parent
class StoryTests(unittest.TestCase):
    def test_reference(self):
        s=compile_story(ROOT/'story.json')
        self.assertEqual(s['duration'],60)
        self.assertEqual(len(s['scenes']),6)
        self.assertEqual(len(s['characters']),2)
        self.assertEqual(s['scenes'][-1]['start'],50)
        self.assertEqual(len(s['dialogue_timeline']),11)
    def invalid(self,edit):
        s=json.loads((ROOT/'story.json').read_text());edit(s)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'story.json';p.write_text(json.dumps(s))
            with self.assertRaises(ValueError):compile_story(p)
    def test_overlap(self):self.invalid(lambda s:s['scenes'][1]['dialogue'][1].update(at=3.0))
    def test_unknown_actor(self):self.invalid(lambda s:s['scenes'][0]['cast'][0].update(character='missing'))
    def test_bad_motion(self):self.invalid(lambda s:s['scenes'][0]['cast'][0].update(motion='teleport'))
    def test_pose_moves(self):
        a=compile_story(ROOT/'story.json')['scenes'][0]['cast'][0]
        self.assertLess(pose(a,0,10)[0][0],pose(a,2,10)[0][0])
        self.assertFalse(pose(a,9,10)[1])
if __name__=='__main__':unittest.main()
