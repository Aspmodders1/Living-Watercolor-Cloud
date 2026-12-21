"""Mechanics and render sanity tests; not a human-quality score."""
import unittest
import numpy as np
from natural_pose_v11 import Engine,atlas,W,H,FPS,WALK_END,FACE_START
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.e=Engine()
 def test_original_pose_count(self):
  self.assertEqual(len(atlas('walk8',4)),8)
  self.assertEqual(len(atlas('sit')),4)
  self.assertEqual(len(atlas('face')),4)
  self.assertEqual(len(set(x.tobytes() for x in atlas('walk8',4))),8)
 def test_walk_continuous_camera_and_framing(self):
  e=self.e
  for t in np.arange(0,WALK_END,1/FPS):
   i,root,pan,scale,pos=e.walk_placement(t)
   box=e.walk8[i][0].getchannel('A').point(lambda p:255 if p>128 else 0).getbbox()
   self.assertGreaterEqual(pos[0]+box[0]*scale,-4)
   self.assertLessEqual(pos[0]+box[2]*scale,W+4)
 def test_support_anchoring(self):
  e=self.e; soles=[x[1] for x in e.walk8]
  # The stance sole remains in the same world place through first/second
  # support phase, even as camera moves. New contact is a separate anchor.
  for group in ((0,1,2,3),(4,5,6,7)):
   anchors=[e.walk8_dist[i]+soles[i] for i in group]
   self.assertLess(max(anchors)-min(anchors),.01)
 def test_sitting_anchor_and_timing(self):
  e=self.e
  self.assertEqual(e.sit_state(0),(0,0))
  self.assertEqual(e.sit_state(2.5),(2,18))
  self.assertEqual(e.sit_state(5.1),(0,0))
  y=[p[1][21+5,1] for p in e.sit]
  self.assertEqual(len(set(y)),1)
 def test_face_and_sitting_crosses(self):
  e=self.e
  for t in [WALK_END+.85,WALK_END+1.4,FACE_START+.8,FACE_START+2.3]:
   self.assertEqual(e.frame(t).size,(W,H))
   self.assertEqual(e.frame(t).mode,'RGB')
if __name__=='__main__':unittest.main()
