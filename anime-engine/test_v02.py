import unittest, math
from motion import ik, choreography,EMOTION
from request import rules,preview,validate_request,compile_request
from plan import validate
class MotionQA(unittest.TestCase):
    def test_ik_length(self):
        for x in (-1,-.3,0,.3,1):
            for z in (-1.4,-.8,-.4,.5):
                k,b=ik((0,0),(x,z),.59,.59,1)
                self.assertAlmostEqual(math.hypot(*k),.59,places=6)
                self.assertAlmostEqual(math.dist(k,b),.59,places=6)
    def test_all_actions_finite(self):
        for action in EMOTION:
            for i in range(101):
                q=choreography(action,3*i/100,i/100,-1,3)
                self.assertTrue(all(math.isfinite(q[k]) for k in ("move","lift","crouch","lean")))
                self.assertGreaterEqual(q["lift"],0)
                for v in (*q["hands"].values(),*q["feet"].values()):self.assertTrue(all(math.isfinite(x) for x in v))
    def test_rules(self):
        for mode in ("action","emotional"):
            for secs in (6,7,30,59,60):
                p=rules("खंडहर में दोस्त दौड़ा कूदा फिर मुस्कुराया",mode,secs)
                self.assertEqual(sum(s["seconds"] for s in p["shots"]),secs)
                self.assertEqual(sum(s["seconds"] for s in preview(p)["shots"]),6)
                self.assertTrue(any(s["hero"] in ("dash","jump") for s in p["shots"]))
    def test_request_no_extra_fields(self):
        q=dict(version=1,request_id="qa",story="A friend is sad",mode="emotional",seconds=30,planner="rules",format="portrait")
        p,src=compile_request(q);self.assertEqual(src,"rules");self.assertEqual(sum(s["seconds"] for s in p["shots"]),30)
        q["token"]="secret";self.assertRaises(ValueError,validate_request,q)
    def test_expression_validation(self):
        p=rules("a sad friend", "emotional",6);p["shots"][0]["hero_emotion"]="angry";validate(p)
        p["shots"][0]["hero_emotion"]="unavailable";self.assertRaises(ValueError,validate,p)
if __name__=="__main__":unittest.main()
