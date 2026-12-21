import unittest,copy,numpy as np
from PIL import Image
from story_cast import CAT,ROOT,LOCATIONS,PaintedCast,load_plan,SHAPES
from refine_cup import CupRig,v14
class V15Tests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(CAT),11)
        digests=set()
        for k,p in CAT.items():
            im=Image.open(ROOT/p['file']);self.assertEqual(im.mode,'RGBA')
            self.assertEqual(list(im.size),p['size'])
            self.assertGreater(im.getchannel('A').getextrema()[1],0);self.assertEqual(im.getchannel('A').getextrema()[0],0)
            x,y=p['mouth'];self.assertTrue(0<x<im.width and 0<y<im.height*.24)
            digests.add(im.tobytes())
        self.assertEqual(len(digests),11)
    def test_plan_identity_and_invalid(self):
        p=load_plan(ROOT/'example-plan.json')
        q=copy.deepcopy(p);q['scenes'][0]['cast']=['bad']
        with self.assertRaises(ValueError):load_plan(q)
        q=copy.deepcopy(p);q['cast'].append({'id':'clone','name':'clone','design':'young_woman'})
        with self.assertRaises(ValueError):load_plan(q)
        q=copy.deepcopy(p);q['scenes'][0]['action']='fly'
        with self.assertRaises(ValueError):load_plan(q)
        q=copy.deepcopy(p);q['scenes'][0]['speech'][0]['speaker']='__narrator__'
        load_plan(q)
    def test_cast_render(self):
        r=PaintedCast()
        for i,k in enumerate(CAT):
            p={'cast':[{'id':'a','name':k,'design':k}]}
            sc={'location':LOCATIONS[i%5],'cast':['a'],'shot':'wide'}
            a=r.frame(sc,p,.1);b=r.frame(sc,p,.2,{'speaker':'a','emotion':'calm'},SHAPES['AA'])
            self.assertNotEqual(a.tobytes(),b.tobytes())
            # Offscreen narration does not activate actor mouth.
            self.assertEqual(r.frame(sc,p,.2,{'speaker':'__narrator__'},SHAPES['AA']).tobytes(),r.frame(sc,p,.2).tobytes())
    def test_cup_reduced_wrist_deflection(self):
        a=CupRig();b=v14.CupRig();old=[];new=[]
        for t in (2.4,2.58,2.8,3.1):
            _,s=a.pose(t);_,o=b.pose(t)
            self.assertEqual(s['cup_count'],1);self.assertLess(s['reach_error'],.001)
            theta=v14.angle(v14.vec(o['arm_wrist'])-v14.vec(o['arm_elbow']))
            phi=b.grip.initial+float(b.rr(t))
            old.append(abs(np.degrees(np.arctan2(np.sin(theta-phi),np.cos(theta-phi)))))
            new.append(s['wrist_deflection_deg'])
        print('Sip wrist deflection V14 versus V15',np.round(old,1),np.round(new,1),flush=True)
        self.assertLess(max(new),max(old))
        for t in (.94,4.65):
            _,s=a.pose(t);self.assertLess(np.linalg.norm(np.array(s['cup_center'])-a.cupcenter),.15)
if __name__=='__main__':unittest.main(verbosity=2)
