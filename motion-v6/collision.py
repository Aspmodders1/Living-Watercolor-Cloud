"""Conservative projected collision checks. Not a full 3D physics solver."""
import math
from kinematics import (geometry,head_disc,torso_disc,ellipse_gap,segment_penetration,arm_geometry,world)
from action_motion import prop_owned

def inspect(scene,states,t):
    findings=[];pair_gaps=[];prop_gaps=[];max_head_hits=0
    actors=list(states)
    heads={k:head_disc(scene['profiles'][k],s) for k,s in states.items()}
    torsos={k:torso_disc(scene['profiles'][k],s) for k,s in states.items()}
    def add(kind,a,b,value,blocking):
        findings.append({'kind':kind,'actor':a,'other':b,'value':round(value,4),'blocking':blocking})
    for i,a in enumerate(actors):
        s=states[a]
        for b in actors[i+1:]:
            other=states[b]
            same_plane=abs((s['root'][1]+s.get('air_height',0))-(other['root'][1]+other.get('air_height',0)))<55
            hug=s.get('hug_partner')==b and other.get('hug_partner')==a
            hg=ellipse_gap(heads[a],heads[b]);tg=ellipse_gap(torsos[a],torsos[b]);pair_gaps.append((hg,tg))
            if hg<-2.:add('head-overlap',a,b,hg,same_plane)
            if tg<(-10 if hug else -12):add('torso-overlap',a,b,tg,same_plane)
    for cid,s in states.items():
        for side in (-1,1):
            a=arm_geometry(scene['profiles'][cid],s,side,scene.get('prop',{}).get('owner')==cid)
            for other,o in states.items():
                if cid==other:continue
                hits=segment_penetration(a['shoulder'],a['elbow'],heads[other])+segment_penetration(a['elbow'],a['wrist'],heads[other])
                max_head_hits=max(max_head_hits,hits)
                if hits>1:add('arm-through-partner-head',cid,other,hits,abs(s['root'][1]-o['root'][1])<55)
    # Lantern body proxy (not the handle, which is an intentional hand contact).
    p=scene.get('studio_prop') or scene.get('prop')
    if p:
        cid=p['owner'];s=states[cid];z=s['root'][2]
        carried=prop_owned(scene,t)==cid if scene.get('studio_prop') else True
        if carried:w=arm_geometry(scene['profiles'][cid],s,-1,not bool(scene.get('studio_prop')))['wrist']
        else:w=p['point']
        obj=((w[0],w[1]+40*z),(23*z,26*z))
        for other,o in states.items():
            tg=ellipse_gap(torsos[other],obj);hg=ellipse_gap(heads[other],obj);prop_gaps.append((tg,hg))
            if hg<-2:add('object-head-overlap',cid,other,hg,True)
            # Other body can be foreground/background: only same-stage physical object interactions are blocked.
            if tg<-9:add('object-torso-overlap',cid,other,tg,True)
        ground=s['root'][1]+s.get('air_height',0)
        if w[1]+66*z>ground+4:add('object-below-ground',cid,'ground',ground-w[1]-66*z,True)
    return {'findings':findings,'pair_gaps':pair_gaps,'prop_gaps':prop_gaps,'arm_partner_head_hits':max_head_hits}
def exact_prop_contacts(scene,director):
    p=scene.get('studio_prop')
    if not p:return []
    out=[]
    for event in ('pickup','release'):
        t=p[event];states=director.scene_states(t,round(t*24000));s=states[p['owner']]
        hand=arm_geometry(scene['profiles'][p['owner']],s,-1)['wrist']
        err=math.dist(hand,p['point'])
        out.append({'event':event,'time':t,'error_world':err,'wrist':list(hand),'anchor':list(p['point'])})
    return out
def preflight(scene,director,hz=30,timeline=None):
    """Fail closed before explicit video render when a projected contact is impossible."""
    issues=[]
    n=math.ceil(scene['duration']*hz)
    for j in range(n+1):
        t=min(j/hz,scene['duration']);states=director.scene_states(t,scene.get('start_sample',0)+round(t*24000),timeline)
        for f in inspect(scene,states,t)['findings']:
            if f['blocking']:issues.append({'time':round(t,5),**f})
        for cid,s in states.items():
            g=geometry(scene['profiles'][cid],s)
            if max(v['reach_error'] for v in g['legs'].values())>1:
                issues.append({'time':t,'kind':'unreachable-leg','actor':cid})
            for side,anchor in s['contact_targets'].items():
                err=math.dist(arm_geometry(scene['profiles'][cid],s,side)['wrist'],anchor)
                if err>2.5:issues.append({'time':t,'kind':'unreachable-contact','actor':cid,'error_world':err})
    for rec in exact_prop_contacts(scene,director):
        if rec['error_world']>1:issues.append({'kind':'unreachable-object',**rec})
    if issues:raise ValueError(f'V6 motion preflight rejected {scene.get("id","scene")}: {issues[:3]} ({len(issues)} samples)')
    return True
