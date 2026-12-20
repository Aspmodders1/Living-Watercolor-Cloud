"""Motion-only numerical QA and optional still poses; never an MP4 or voice generation."""
import argparse,itertools,math,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab'),str(ROOT)]
from natural_motion import NaturalDirector
from kinematics import geometry,arm_geometry,head_disc,world,support,finger_geometry
from collision import inspect,exact_prop_contacts,preflight
from catalog import load_catalog,resolve,AGES
from story import compile_chapter,validate_story,read_json
from pipeline import schedule,dump,RATE
from scene_bridge import SpeakerTimeline
from visual import background
from render_v6 import paint_stage
from PIL import Image,ImageDraw,ImageFont
import numpy as np

def demo_scenes():
    raw=read_json(ROOT/'studio/demo-story.json');al=read_json(ROOT/'character-engine/demo-alignment.json')
    out=[]
    for group in validate_story(raw):
        cfg,b=compile_chapter(raw,group,ROOT/'character-engine/demo-catalog.json')
        ids={s['id'] for s in group}
        rows,n=schedule(cfg,{**al,'cues':[c for c in al['cues'] if c['scene_id'] in ids]},b)
        timeline=SpeakerTimeline(rows)
        for sc in cfg['scenes']:out.append((sc,NaturalDirector(sc,sc['rows'],cfg['characters'],cfg['seed']),timeline,cfg['seed']))
    return out

def pair_scene(catalog,a,b,gap=300):
    profiles={cid:resolve(catalog,cid) for cid in (a,b)}
    cast=[]
    for cid,other,sign in ((a,b,-1),(b,a,1)):
        point=[360+sign*gap/2,1100,1.5*AGES[catalog[cid]['age']][0]]
        cast.append({'character':cid,'motion':'idle','emotion':'kind','from':point,'to':point.copy(),'facing':-sign,
                     'actions':[{'kind':'hug','from':.5,'to':3.5,'target':other}]})
    return {'id':f'hug-{a}-{b}','duration':4,'cast':cast,'profiles':profiles,'location':'garden','mood':'warm','weather':'clear'}

def pair_matrix(hz=24):
    catalog=load_catalog(ROOT/'character-engine/demo-catalog.json');report=[];total=0
    for a,b in itertools.combinations(catalog,2):
        sc=pair_scene(catalog,a,b);d=NaturalDirector(sc,[],catalog,145);contacts=0;maxcontact=0.;minhead=1e6;blocking=0;maxleg=0.;maxarm=0.
        for i in range(4*hz+1):
            t=i/hz;states=d.scene_states(t,round(t*RATE));c=inspect(sc,states,t);blocking+=sum(f['blocking'] for f in c['findings'])
            minhead=min(minhead,min((g[0] for g in c['pair_gaps']),default=1e6))
            for cid,s in states.items():
                p=sc['profiles'][cid];g=geometry(p,s);maxleg=max(maxleg,max(v['reach_error'] for v in g['legs'].values()))
                for side,q in s['contact_targets'].items():
                    arm=arm_geometry(p,s,side);maxarm=max(maxarm,abs(math.dist(arm['shoulder'],arm['elbow'])-arm['l1']),abs(math.dist(arm['elbow'],arm['wrist'])-arm['l2']))
                    contacts+=1;maxcontact=max(maxcontact,math.dist(arm['wrist'],q))
            total+=1
        row={'pair':[a,b],'ages':[catalog[a]['age'],catalog[b]['age']],'style':d.hugs[0].style,'contact_samples':contacts,
             'max_contact_error_world':maxcontact,'min_head_gap_world':minhead,'blocked_collision_samples':blocking,
             'max_leg_reach_error_world':maxleg,'max_arm_bone_error_world':maxarm}
        report.append(row)
        if blocking or maxcontact>2.5 or contacts<10 or maxleg>1 or maxarm>1e-5:raise AssertionError(row)
    return {'pairs':len(report),'pose_samples':total,'styles':{kind:sum(r['style']==kind for r in report) for kind in ('full','side')},
            'max_contact_error_world':max(r['max_contact_error_world'] for r in report),
            'min_head_gap_world':min(r['min_head_gap_world'] for r in report),
            'blocked_collision_samples':sum(r['blocked_collision_samples'] for r in report),'details':report}

def audit(demos,hz=120):
    count=dict(scene_samples=0,actor_samples=0,legs=0,arms=0,acoustic_samples=0,hug_contacts=0,planted_foot_pairs=0,two_foot_balance_samples=0,gesture_avoidance_samples=0,
               run_flight_samples=0,jump_flight_samples=0)
    metric=dict(max_leg_error=0.,max_leg_bone_error=0.,max_arm_bone_error=0.,max_planted_slip=0.,max_two_foot_balance_error=0.,
                max_hug_contact_error=0.,max_exact_prop_contact_error=0.,max_adjacent_knee_delta=0.,max_adjacent_hip_delta=0.,
                max_adjacent_wrist_delta=0.,max_adjacent_elbow_delta=0.,max_adjacent_head_delta=0.,max_air_height=0.,min_head_gap=1e6,min_torso_gap=1e6,
                min_lantern_torso_gap=1e6,max_partner_head_arm_hits=0)
    collisions=[];scene_results=[];props=[];actions=set();phases=set();mouth_fail=0
    for sc,d,timeline,seed in demos:
        prev={};local_actions=set();local_phases=set()
        for j in range(round(sc['duration']*hz)+1):
            t=j/hz;sample=sc['start_sample']+round(t*RATE);states=d.scene_states(t,sample,timeline);c=inspect(sc,states,t)
            count['scene_samples']+=1;metric['max_partner_head_arm_hits']=max(metric['max_partner_head_arm_hits'],c['arm_partner_head_hits'])
            for f in c['findings']:
                if f['blocking']:collisions.append({'scene':sc['id'],'time':round(t,4),**f})
            for hg,tg in c['pair_gaps']:metric['min_head_gap']=min(metric['min_head_gap'],hg);metric['min_torso_gap']=min(metric['min_torso_gap'],tg)
            for tg,hg in c['prop_gaps']:metric['min_lantern_torso_gap']=min(metric['min_lantern_torso_gap'],tg)
            for cid,s in states.items():
                p=sc['profiles'][cid];g=geometry(p,s);count['actor_samples']+=1
                actions.add(s['action']);phases.add(s['phase_name']);local_actions.add(s['action']);local_phases.add(s['phase_name'])
                if s.get('locomotion','idle')!='idle':actions.add(s['locomotion']);local_actions.add(s['locomotion'])
                if s.get('avoidance'):count['gesture_avoidance_samples']+=1
                _,viseme,mouth=timeline.sample(cid,sample);count['acoustic_samples']+=1
                if s['viseme']!=viseme or not np.array_equal(s['mouth'],mouth):mouth_fail+=1
                sup=support(s,p,g)
                if len(sup['feet'])==2:
                    count['two_foot_balance_samples']+=1;metric['max_two_foot_balance_error']=max(metric['max_two_foot_balance_error'],sup['outside'])
                if not sup['feet']:
                    key='jump_flight_samples' if s['action']=='jump' else 'run_flight_samples'
                    count[key]+=1;metric['max_air_height']=max(metric['max_air_height'],s['air_height'])
                hips=world(s,(g['hip_x'],g['hip_y']));head=head_disc(p,s,g)[0];knees={};wrists={};elbows={};feet={}
                for side,v in g['legs'].items():
                    count['legs']+=1;metric['max_leg_error']=max(metric['max_leg_error'],v['reach_error'])
                    metric['max_leg_bone_error']=max(metric['max_leg_bone_error'],abs(math.dist(v['hip'],v['knee'])-v['l1']),abs(math.dist(v['knee'],v['ankle'])-v['l2']))
                    knees[side]=world(s,v['knee']);feet[side]=(world(s,v['ankle']),v['planted'],v['target_world'])
                    if cid in prev:
                        old=prev[cid]['feet'][side]
                        if old[1] and v['planted']:
                            count['planted_foot_pairs']+=1;metric['max_planted_slip']=max(metric['max_planted_slip'],math.dist(old[0],feet[side][0]))
                for side in (-1,1):
                    a=arm_geometry(p,s,side,sc.get('prop',{}).get('owner')==cid);count['arms']+=1;wrists[side]=a['wrist'];elbows[side]=a['elbow']
                    metric['max_arm_bone_error']=max(metric['max_arm_bone_error'],abs(math.dist(a['shoulder'],a['elbow'])-a['l1']),abs(math.dist(a['elbow'],a['wrist'])-a['l2']))
                    if s['action']=='hug' and side in s['contact_targets']:
                        count['hug_contacts']+=1;metric['max_hug_contact_error']=max(metric['max_hug_contact_error'],math.dist(a['wrist'],s['contact_targets'][side]))
                if cid in prev:
                    old=prev[cid]
                    metric['max_adjacent_knee_delta']=max(metric['max_adjacent_knee_delta'],*(math.dist(knees[k],old['knees'][k]) for k in knees))
                    metric['max_adjacent_wrist_delta']=max(metric['max_adjacent_wrist_delta'],*(math.dist(wrists[k],old['wrists'][k]) for k in wrists))
                    metric['max_adjacent_elbow_delta']=max(metric['max_adjacent_elbow_delta'],*(math.dist(elbows[k],old['elbows'][k]) for k in elbows))
                    metric['max_adjacent_hip_delta']=max(metric['max_adjacent_hip_delta'],math.dist(hips,old['hip']))
                    metric['max_adjacent_head_delta']=max(metric['max_adjacent_head_delta'],math.dist(head,old['head']))
                prev[cid]={'feet':feet,'knees':knees,'wrists':wrists,'elbows':elbows,'hip':hips,'head':head}
        for rec in exact_prop_contacts(sc,d):
            props.append({'scene':sc['id'],**rec});metric['max_exact_prop_contact_error']=max(metric['max_exact_prop_contact_error'],rec['error_world'])
        scene_results.append({'id':sc['id'],'duration':sc['duration'],'actions':sorted(local_actions),'phases':sorted(local_phases),'hug_fits':[h.fit_report for h in d.hugs]})
    checks={'fixed_leg_lengths':metric['max_leg_bone_error']<1e-5,'fixed_arm_lengths':metric['max_arm_bone_error']<1e-5,
            'reachable_legs':metric['max_leg_error']<1,'no_planted_slip':metric['max_planted_slip']<.01,
            'balanced_two_feet':metric['max_two_foot_balance_error']<1,'hug_contacts':count['hug_contacts']>0 and metric['max_hug_contact_error']<2.5,
            'prop_contacts':len(props)==2 and metric['max_exact_prop_contact_error']<1.,'no_blocking_collision':not collisions,
            'smooth_joints_120hz':max(metric['max_adjacent_knee_delta'],metric['max_adjacent_hip_delta'],metric['max_adjacent_wrist_delta'],metric['max_adjacent_elbow_delta'],metric['max_adjacent_head_delta'])<12,
            'acoustic_visemes_unchanged':mouth_fail==0,'run_and_jump_flight':count['run_flight_samples']>0 and count['jump_flight_samples']>0}
    return {'status':'PASS' if all(checks.values()) else 'FAIL','hz':hz,'counts':count,'metrics':metric,'checks':checks,
            'collisions':collisions[:30],'mouth_mismatches':mouth_fail,'prop_contacts':props,'actions':sorted(actions),'phases':sorted(phases),'scenes':scene_results}

def still_sheet(demos,out):
    # Twelve individually sampled stills. No video file, no animation encode.
    poses=[(0,1.1,'Wave'),(0,1.3,'Run'),(0,6.65,'Jump / flight'),(2,1.6,'Crouch'),
           (2,3.75,'Hug / approach'),(2,5.0,'Hug / contact'),(2,6.4,'Hug / release'),(3,2.0,'Sit / support'),
           (3,7.2,'Stand / rise'),(4,1.16,'Pickup / contact'),(4,4.5,'Carry / grip'),(4,6.748,'Place / contact')]
    w,h=240,426;sheet=Image.new('RGB',(4*w,3*(h+34)),(241,229,207));draw=ImageDraw.Draw(sheet)
    for i,(n,t,label) in enumerate(poses):
        sc,d,timeline,seed=demos[n];im=background((360,640),sc,seed)
        paint_stage(im,sc,d,t,sc['start_sample']+round(t*RATE),timeline,seed)
        x=i%4*w;y=i//4*(h+34);sheet.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y));draw.text((x+10,y+h+8),label,fill=(40,39,36))
    sheet.save(out/'V6-pose-sheet.png')
    cat=load_catalog(ROOT/'character-engine/demo-catalog.json');sheet=Image.new('RGB',(3*w,2*(h+34)),(241,229,207));draw=ImageDraw.Draw(sheet)
    for j,(a,b) in enumerate((('naina','dev'),('tara','dev'))):
        sc=pair_scene(cat,a,b);d=NaturalDirector(sc,[],cat,145)
        for i,(t,label) in enumerate(((.9,'Approach'),(2.,'Contact'),(3.1,'Release'))):
            im=background((360,640),sc,108);paint_stage(im,sc,d,t,round(t*RATE),None,108)
            x=i*w;y=j*(h+34);sheet.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y))
            draw.text((x+9,y+h+8),f'{d.hugs[0].style} · {label}',fill=(40,39,36))
    sheet.save(out/'V6-hug-still-comparison.png')
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--stills',action='store_true');a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True);demos=demo_scenes();report=audit(demos);report['pair_matrix']=pair_matrix()
    report['limitations']=['Screen-plane procedural 2.5D rig; projected collision proxies, not volumetric simulation.',
                           'Authored actions/locations; impossible or obstructed staging fails preflight.',
                           'Acoustic timing is unchanged; no fresh voice synthesis or video encoding in this QA.',
                           'Naturalness remains a subjective visual judgment; still poses and numerical continuity only in this run.']
    dump(a.out/'V6-motion-QA.json',report)
    if a.stills:still_sheet(demos,a.out)
    print(json.dumps({k:v for k,v in report.items() if k not in ('scenes','pair_matrix','collisions')},indent=2),flush=True)
    print('Hug pair matrix:',{k:v for k,v in report['pair_matrix'].items() if k!='details'})
    if report['status']!='PASS':raise SystemExit('Motion QA gate failed')
if __name__=='__main__':main()
