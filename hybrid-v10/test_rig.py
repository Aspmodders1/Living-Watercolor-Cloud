import unittest
from PIL import Image
from render_motion_test import ROOT,blink,body_map,face_map,camera,rect_for,paint_frame,cover
class RigTests(unittest.TestCase):
    def test_blinks(self):
        self.assertGreater(blink(1.7,0),.95)
        self.assertLess(blink(.6,0),.01)
        self.assertNotEqual(face_map(477,142,1.7),face_map(477,142,.6))
    def test_body(self):
        for p in ((440,1519),(555,1512)):
            a=body_map(*p,0);b=body_map(*p,2)
            self.assertLess(abs(a[0]-b[0]),.02)
            self.assertLess(abs(a[1]-b[1]),.02)
        self.assertNotEqual(body_map(695,730,0),body_map(695,730,2))
    def test_camera(self):
        self.assertEqual([camera(t)[-1] for t in (0,4,8)],['wide','medium','close'])
        for t in (0,4,8):
            z,x,y,_=camera(t);r=rect_for(z,x,y)
            self.assertGreaterEqual(r[0],0);self.assertGreaterEqual(r[1],0)
            self.assertLessEqual(r[2],720.001);self.assertLessEqual(r[3],1280.001)
    def test_assets(self):
        a=Image.open(ROOT/'assets/character.png');self.assertEqual(a.mode,'RGBA')
        self.assertEqual(a.size,(1024,1536));self.assertEqual(a.getpixel((0,0))[3],0)
        b=cover(Image.open(ROOT/'assets/courtyard.png'));self.assertEqual(paint_frame(a,b,1).size,(720,1280))
if __name__=='__main__':unittest.main()
