import copy,json,math,sys,unittest,tempfile
from pathlib import Path
from PIL import Image
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2')]
from catalog import *
from compile_cast import compile_cast,validate_alignment
from rig import paint,geometry
from motion import Director
from visemes import SHAPES
from pipeline import schedule,read_json
from render_cast import geometry_qa

class CharacterTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.catalog=load_catalog(ROOT/'character-engine/demo-catalog.json');cls.cfg,cls.block=compile_cast(ROOT/'character-engine/demo-story.json',ROOT/'character-engine/demo-catalog.json')
    cls.al=read_json(ROOT/'character-engine/demo-alignment.json');validate_alignment(cls.cfg,cls.al)
    cls.rows,cls.n=schedule(cls.cfg,cls.al,cls.block)
    cls.directors=[Director(sc,sc['rows'],cls.cfg['characters'],108+i) for i,sc in enumerate(cls.cfg['scenes'])]
 def test_catalog_distinct_all_design_families(self):
    p=self.catalog
    self.assertEqual(len(p),len(set(identity_hash(v) for v in p.values())))
    self.assertEqual(set(x['age'] for x in p.values()),set(AGES))
    self.assertEqual(set(x['hair'] for x in p.values()),HAIR)
    self.assertEqual({o['kind'] for v in p.values() for o in v['wardrobe'].values()},CLOTHES)
 def test_seeded_generation(self):
    p=generate('a','अ',1234,'adult');q=generate('a','अ',1234,'adult')
    self.assertEqual(p,q);self.assertNotEqual(identity_hash(p),identity_hash(generate('a','अ',1235,'adult')))
    x=generate('a','अ',1234,'adult',{'face':'oval','kind':'kurta','build':'broad','hair':'curly','pattern':'floral'})
    self.assertEqual((x['face'],x['build'],x['hair'],x['wardrobe']['default']['kind'],x['wardrobe']['default']['pattern']),('oval','broad','curly','kurta','floral'))
 def test_reject_invalid_profile(self):
    p=copy.deepcopy(self.catalog['meera']);p['skin']='not-a-color'
    with self.assertRaises(ValueError):validate_profile('meera',p)
    p=copy.deepcopy(self.catalog['tara']);p['facial_hair']='beard'
    with self.assertRaises(ValueError):validate_profile('tara',p)
    p=copy.deepcopy(self.catalog['meera']);p['wardrobe']['default']['kind']='invalid'
    with self.assertRaises(ValueError):validate_profile('meera',p)
 def test_wardrobe_does_not_mutate_identity(self):
    a=resolve(self.catalog,'meera','default');b=resolve(self.catalog,'meera','rain')
    self.assertEqual(a['identity_hash'],b['identity_hash']);self.assertNotEqual(a['outfit'],b['outfit'])
    b['skin']='#FFFFFF';self.assertNotEqual(b['skin'],self.catalog['meera']['skin'])
    with self.assertRaises(ValueError):resolve(self.catalog,'meera','missing')
 def test_alignment_and_exact_audio(self):
    self.assertEqual(len(self.rows),10);self.assertEqual(len(self.cfg['characters']),9)
    self.assertEqual(self.n,39*24000)
    a=copy.deepcopy(self.al);a['cues'][0]['text']='wrong'
    with self.assertRaises(ValueError):validate_alignment(self.cfg,a)
 def test_joint_lengths_and_stance_all_cast(self):
    r=geometry_qa(self.cfg,self.directors)
    self.assertGreater(r['leg_samples'],10000)
    self.assertLess(r['max_retargeted_reach_error_world'],.0001);self.assertLess(r['max_planted_slip_world'],.0001)
    self.assertLess(r['max_local_bone_length_error'],.0001)
 def test_no_age_or_build_collapse(self):
    gs=[]
    for cid,p in self.catalog.items():
        a={'character':cid,'motion':'idle','emotion':'kind','from':[360,1100,2*AGES[p['age']][0]],'to':[360,1100,2*AGES[p['age']][0]]}
        d=Director({'duration':3,'cast':[a]},[],self.catalog,108);s=d.sample(cid,1,24000,SHAPES['REST'],'REST')
        g=geometry(p,s);gs.append((round(g['hip_y'],3),g['shoulders'],g['hx'],g['torso'],s['root'][2]))
    self.assertGreaterEqual(len(set(gs)),7)
 def test_raster_distinct_and_mouth_works_every_profile(self):
    hashes=set()
    for cid,p in self.catalog.items():
        a={'character':cid,'motion':'idle','emotion':'kind','from':[360,1100,1.7],'to':[360,1100,1.7]}
        d=Director({'duration':3,'cast':[a]},[],self.catalog,108);ims=[]
        for v in ('REST','AA','REST'):
            s=d.sample(cid,1,24000,SHAPES[v],v);im=Image.new('RGB',(360,640),(242,228,205));paint(im,resolve(self.catalog,cid),s)
            ims.append(np.asarray(im).astype(np.int16))
        self.assertTrue(np.array_equal(ims[0],ims[2]),cid)
        self.assertGreater(np.abs(ims[0]-ims[1]).sum(),300,cid)
        hashes.add(hashlib.sha256(ims[0].tobytes()).hexdigest())
    self.assertEqual(len(hashes),9)
 def test_repeated_actor_identity_across_shots(self):
    p=[sc['profiles']['meera'] for sc in self.cfg['scenes'] if 'meera' in sc['profiles']]
    self.assertEqual(len(p),2);self.assertEqual(p[0]['identity_hash'],p[1]['identity_hash'])
    self.assertNotEqual(p[0]['outfit_id'],p[1]['outfit_id'])
 def test_face_pixels_stable_in_wardrobe_swap(self):
    cid='meera';a={'character':cid,'motion':'idle','emotion':'kind','from':[360,1100,2],'to':[360,1100,2]}
    d=Director({'duration':3,'cast':[a]},[],self.catalog,108);s=d.sample(cid,1,24000,SHAPES['REST'],'REST')
    arr=[]
    for wardrobe in ('default','rain'):
        im=Image.new('RGB',(720,1280),(242,228,205));paint(im,resolve(self.catalog,cid,wardrobe),s);arr.append(np.asarray(im))
    # Upper skull/face stays byte-identical; clothing differences are confined to its layers.
    ys=np.where(np.any(arr[0]!=np.array([242,228,205]),axis=2).any(axis=1))[0];top=int(ys.min());cut=top+135
    self.assertTrue(np.array_equal(arr[0][top:cut],arr[1][top:cut]))
    self.assertFalse(np.array_equal(arr[0],arr[1]))
if __name__=='__main__':unittest.main()
