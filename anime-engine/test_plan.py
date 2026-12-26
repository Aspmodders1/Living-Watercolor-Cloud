import unittest
from plan import demo,validate
class Contract(unittest.TestCase):
    def test_durations(self):
        for m in ("emotional","action"):
            for sec in range(2,61):
                p=demo(m,sec)
                self.assertEqual(sum(s["seconds"] for s in p["shots"]),sec)
                validate(p)
    def test_bad_action(self):
        p=demo("action",8);p["shots"][0]["hero"]="execute shell";self.assertRaises(ValueError,validate,p)
    def test_overlength(self):
        p=demo("action",60);p["shots"]*=2;self.assertRaises(ValueError,validate,p)
    def test_modes(self):
        self.assertNotEqual(demo("action",8)["shots"],demo("emotional",8)["shots"])
if __name__=="__main__":unittest.main()
