import unittest,copy,math,sys
from pathlib import Path
from PIL import Image
import numpy as np
from natural_motion import ROOT,NaturalDirector,NaturalGait
from kinematics import geometry,world,arm_geometry,finger_geometry,head_disc,support
from collision import inspect,preflight,exact_prop_contacts
from qa_motion import demo_scenes,pair_scene
from catalog import load_catalog
from visemes import SHAPES
from render_v6 import paint_stage,render_frame,CheckedDirector
from visual import background
from story_render import field_noise
class MotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demos=demo_scenes();cls.catalog=load_catalog(ROOT/'character-engine/demo-catalog.json')
    def test_seat_holds_until_stand(self):
        sc,d,_,_=self.demos[3];p=sc['profiles']['dadi']
        hip=lambda t:geometry(p,d.scene_states(t,round(t*24000))['dadi'])['hip_y']
        self.assertAlmostEqual(hip(3.),285.,places=7)
        self.assertAlmostEqual(hip(6.25),285.,places=7)
        self.assertGreater(hip(7.0),hip(0.));self.assertLess(hip(7.0),hip(3.))
        self.assertAlmostEqual(hip(8.8),hip(0.),places=7)
        for t in (1.2,3,6.25,7,8.6):
            s=d.scene_states(t,round(t*24000))['dadi']
            self.assertEqual(len(support(s,p)['feet']),2);self.assertLess(support(s,p)['outside'],.1)
    def test_walk_planted_stance(self):
        sc,d,_,_=self.demos[1];p=sc['profiles']['meera'];prev=None;planted=0
        for i in range(241):
            s=d.scene_states(i/120,i*200)['meera'];g=geometry(p,s)
            self.assertLess(max(v['reach_error'] for v in g['legs'].values()),1e-5)
            if prev:
                for side,v in g['legs'].items():
                    if v['planted'] and prev[1]['legs'][side]['planted']:
                        self.assertLess(math.dist(world(s,v['ankle']),world(prev[0],prev[1]['legs'][side]['ankle'])),1e-6);planted+=1
            prev=s,g
        self.assertGreater(planted,50)
    def test_run_flight_and_finish(self):
        sc,d,_,_=self.demos[0];air=[]
        for i in range(360):
            s=d.scene_states(i/120,i*200)['aarav']
            if not any(v['planted'] for v in s['legs'].values()):air.append(s['air_height'])
        self.assertTrue(air);self.assertGreater(max(air),.1)
        self.assertTrue(all(v['planted'] for v in d.scene_states(4.,96000)['aarav']['legs'].values()))
    def test_jump_phases_and_held_prop(self):
        sc,d,_,_=self.demos[0];p=sc['profiles']['tara'];phases=set();maxair=0;prev=None
        for i in range(684,913):
            t=i/120;ss=d.scene_states(t,i*200);s=ss['tara'];g=geometry(p,s);phases.add(s['phase_name'])
            maxair=max(maxair,s['air_height'])
            if s['air_height']>.01:self.assertTrue(all(not v['planted'] for v in s['legs'].values()))
            self.assertFalse([f for f in inspect(sc,ss,t)['findings'] if f['blocking']])
            q=world(s,(g['hip_x'],g['hip_y']))
            if prev:self.assertLess(math.dist(q,prev),6)
            prev=q
        self.assertGreater(maxair,85)
        self.assertTrue({'anticipation','takeoff','airborne','landing','recovery'}<=phases)
    def test_adult_hug_shared_contacts(self):
        sc,d,_,_=self.demos[2];h=d.hugs[0];t=(h.start+h.end)/2;ss=d.scene_states(t,round(t*24000))
        self.assertEqual(h.style,'full');self.assertEqual(ss['naina']['hug_partner'],'dev')
        self.assertEqual(ss['dev']['hug_partner'],'naina')
        for cid,s in ss.items():
            self.assertEqual(len(s['contact_targets']),2)
            for side,anchor in s['contact_targets'].items():
                a=arm_geometry(sc['profiles'][cid],s,side);self.assertLess(math.dist(a['wrist'],anchor),1.)
                self.assertAlmostEqual(math.dist(a['shoulder'],a['elbow']),a['l1'],places=6)
                self.assertAlmostEqual(math.dist(a['elbow'],a['wrist']),a['l2'],places=6)
        self.assertFalse([f for f in inspect(sc,ss,t)['findings'] if f['blocking']])
    def test_adult_child_hug(self):
        sc=pair_scene(self.catalog,'tara','dev');d=NaturalDirector(sc,[],self.catalog,145)
        self.assertEqual(d.hugs[0].style,'side')
        self.assertTrue(preflight(sc,d,hz=24))
        ss=d.scene_states(2.,48000)
        self.assertGreater(ss['dev']['pose_drop'],ss['tara']['pose_drop'])
        self.assertTrue(all(s['contact_targets'] for s in ss.values()))
    def test_one_sided_hug_invites_partner(self):
        sc=pair_scene(self.catalog,'naina','dev');sc['cast'][1]['actions']=[]
        d=NaturalDirector(sc,[],self.catalog,145);self.assertEqual(d.scene_states(2,48000)['dev']['action'],'hug')
    def test_invalid_hug_conflict_rejected(self):
        sc=pair_scene(self.catalog,'naina','dev');sc['cast'][1]['actions']=[{'kind':'wave','from':1,'to':2}]
        with self.assertRaises(ValueError):NaturalDirector(sc,[],self.catalog,1)
    def test_too_short_hug_rejected(self):
        sc=pair_scene(self.catalog,'naina','dev')
        for a in sc['cast']:a['actions'][0]['to']=1.1
        with self.assertRaises(ValueError):NaturalDirector(sc,[],self.catalog,1)
    def test_collision_detects_overlap(self):
        sc=pair_scene(self.catalog,'naina','dev',gap=20)
        for a in sc['cast']:a['actions']=[]
        d=NaturalDirector(sc,[],self.catalog,1);r=inspect(sc,d.scene_states(1,24000),1)
        self.assertTrue(any(f['kind']=='head-overlap' and f['blocking'] for f in r['findings']))
        with self.assertRaises(ValueError):preflight(sc,d,10)
    def test_pick_place_exact_grip(self):
        sc,d,_,_=self.demos[4]
        for r in exact_prop_contacts(sc,d):self.assertLess(r['error_world'],.001)
        for t in (1.16,3.2,6.748):self.assertAlmostEqual(d.scene_states(t,round(t*24000))['meera']['grip'][-1],1.)
        p=sc['profiles']['meera'];s=d.scene_states(3.2,76800)['meera'];g=geometry(p,s)
        a=arm_geometry(p,s,-1);f=finger_geometry(s,a,-1,g['limb'])
        self.assertEqual(f['grip'],1.)
        self.assertFalse([x for x in inspect(sc,d.scene_states(3.2,76800),3.2)['findings'] if x['blocking']])
    def test_unreachable_prop_rejected(self):
        sc=copy.deepcopy(self.demos[4][0]);sc['studio_prop']['point']=[-400,100]
        d=NaturalDirector(sc,[],{},1)
        self.assertGreater(max(x['error_world'] for x in exact_prop_contacts(sc,d)),100)
        with self.assertRaises(ValueError):preflight(sc,d,10)
    def test_reach_hand_anchor(self):
        sc=copy.deepcopy(self.demos[4][0]);a=sc['cast'][0];a['actions']=[{'kind':'reach','from':.5,'to':2.5}]
        d=NaturalDirector(sc,[],{},1);s=d.scene_states(1.5,36000)['meera']
        self.assertLess(math.dist(arm_geometry(sc['profiles']['meera'],s,-1)['wrist'],sc['studio_prop']['point']),.001)
    def test_finger_multijoint_lengths(self):
        sc,d,_,_=self.demos[0];s=d.scene_states(1.1,26400)['tara'];p=sc['profiles']['tara'];g=geometry(p,s);a=arm_geometry(p,s,1)
        f0=finger_geometry(s,a,1,g['limb'],grip=0);f1=finger_geometry(s,a,1,g['limb'],grip=1)
        self.assertEqual(len(f0['fingers']),4);self.assertEqual(len(f0['thumb']),3)
        for f,k in zip(f0['fingers'],f1['fingers']):
            self.assertEqual(len(f),4)
            for j in range(3):self.assertAlmostEqual(math.dist(f[j],f[j+1]),math.dist(k[j],k[j+1]),places=6)
            self.assertGreater(math.dist(f[-1],k[-1]),1.)
    def test_turn_preserves_exact_mouth(self):
        sc,d,timeline,_=self.demos[0];t=5.;center=sc['start_sample']+round(t*24000)
        s=d.scene_states(t,center,timeline)['aarav'];_,v,m=timeline.sample('aarav',center)
        self.assertEqual(s['viseme'],v);self.assertTrue(np.array_equal(s['mouth'],m));self.assertLess(s['body_width'],.9);self.assertGreater(s['face_yaw'],.5)
    def test_emotion_changes_posture(self):
        sc=copy.deepcopy(self.demos[2][0]);a=sc['cast'][0];a['actions']=[];sc['cast'][1]['actions']=[]
        a['emotion']='sad';d=NaturalDirector(sc,[],{},7);sad=d.scene_states(1.5,36000)[a['character']]
        a['emotion']='happy';d=NaturalDirector(sc,[],{},7);happy=d.scene_states(1.5,36000)[a['character']]
        self.assertGreater(sad['torso_lean'],happy['torso_lean'])
    def test_scene_render_adapter_single_still(self):
        sc,d,timeline,seed=self.demos[2];bg=background((360,640),sc,seed);grain=field_noise(360,640,seed);t=5.
        a,ss,_,mode,err=render_frame(sc,{'seed':seed},d,t,sc['start_sample']+round(t*24000),bg,grain,timeline)
        b,_,_,_,_=render_frame(sc,{'seed':seed},d,t,sc['start_sample']+round(t*24000),bg,grain,timeline)
        self.assertEqual(a.size,(360,640));self.assertEqual(a.tobytes(),b.tobytes())
        self.assertLess(err,1e-6);self.assertEqual(ss['naina']['action'],'hug')
    def test_checked_director_gate(self):
        sc=copy.deepcopy(self.demos[4][0]);sc['studio_prop']['point']=[-400,100]
        with self.assertRaises(ValueError):CheckedDirector(sc,[],{},1)
if __name__=='__main__':unittest.main()
