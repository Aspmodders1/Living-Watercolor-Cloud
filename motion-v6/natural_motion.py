"""Stateful-in-design, pure-in-time V6 body choreography.
Each sample is independently reproducible at any frame rate. The acoustic viseme is not touched.
"""
from __future__ import annotations
import math,sys,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT)]
from motion import Director,Gait,clamp,ease,lerp,pulse
from visemes import SHAPES
from catalog import AGES
from kinematics import (geometry,dimensions,body_point,world,local,shoulder_point,head_disc,torso_disc,
                        arm_geometry,arm_lengths,neutral_target,ellipse_gap,support,smooth,blend,segment_penetration,segment_clearance)
def wave_weight(t,a,b,r=.4):return pulse(t,a,b,min(r,(b-a)*.45))
class NaturalGait(Gait):
    def __init__(self,actor,duration):
        super().__init__(actor,duration)
        # Running has an overlapping swing window at step exchange: both feet
        # may leave the ground briefly. Contact events remain world-anchored.
        if actor['motion']=='run' and self.n:
            self.events={side:[(max(0.,a-.10/self.n),min(1.,b+.08/self.n),q) for a,b,q in events] for side,events in self.events.items()}
    def foot(self,side,u,z):
        current=self.contact(side,0)
        for start,end,target in self.events[side]:
            if u<start:break
            if u<end:
                f=clamp((u-start)/(end-start));q=lerp(current,target,ease(f))
                lift=(21 if self.a['motion']=='run' else 12)*z*math.sin(math.pi*f)**2
                return (q[0],q[1]-lift),False
            current=target
        return current,True
    def sample(self,t):
        g=super().sample(t);x,y,z=g['root'];u=g['progress']
        # Velocity is derived from the actual displacement and quintic trajectory.
        q=clamp(t/max(.001,self.end))
        velocity=math.dist(self.a['from'][:2],self.a['to'][:2])*30*q*q*(1-q)**2/max(.001,self.end) if self.moving else 0
        speed=clamp(velocity/(120*z))
        g['speed']=speed;g['locomotion']=self.a['motion'] if speed>1e-5 else 'idle';g['swing']=math.sin(math.pi*u*self.n)*speed
        g['pelvis']+=speed*(1.4+2.2*math.sin(math.pi*u*self.n)**2)
        g['hip_shift']=0.;g['velocity']=velocity
        for side,v in g['legs'].items():
            v['pitch']=0.
            for a,b,_ in self.events[side]:
                if a<u<b:
                    f=(u-a)/(b-a);v['pitch']=.16*math.sin(math.tau*f)*math.sin(math.pi*f)
        feet=[v['target'][0] for v in g['legs'].values() if v['planted']]
        if feet:g['hip_shift']=clamp(sum(feet)/len(feet)*.10,-5,5)*speed
        g['gait_air']=0.
        if self.a['motion']=='run' and not feet:
            # A small ballistic-looking flight follows the real swing clearance.
            lifts=[]
            for side,events in self.events.items():
                for a,b,_ in events:
                    if a<u<b:lifts.append(21*z*math.sin(math.pi*(u-a)/(b-a))**2)
            lift=min(lifts,default=0.)*.65
            g['root']=(x,y-lift,z);g['gait_air']=lift;g['facing']=self.facing
            for v in g['legs'].values():v['target']=local(g,v['target_world'])
        return g
def stationary_leg_retarget(s):
    for v in s['legs'].values():v['target']=local(s,v['target_world'])
def motion_fields(s):
    s.update(pose_drop=0.,arm_targets={},world_arms={},arm_bend={},air_height=s.get('gait_air',0.),action='idle',action_weight=0.,
             grip={-1:.12,1:.12},finger_spread={-1:.22,1:.22},body_width=1.,head_width=1.,head_shift=0.,
             knee_bend={},face_yaw=0.,layer_arms={},phase_name={'walk':'walking','run':'running'}.get(s.get('locomotion'),'rest'),contact_targets={})
    return s
def action_at(actions,t):
    return next((a for a in actions if a['from']<=t<a['to']),None)
def seated_pose(p,s,amount,effort):
    # Street/room bench is 75 local units above floor, matching studio.visual.seat.
    base=geometry(p,s)['hip_y'];s['pose_drop']=max(0.,285-base)*amount
    s['torso_lean']+=7*amount+18*effort
    s['body_width']=1-.16*amount;s['head_width']=1-.07*amount
    # Hands move towards the thighs while seated, with separate wrist pose.
    for side in (-1,1):
        s['arm_targets'][side]=lerp(neutral_target(p,s,side),(side*32+10,220),amount)
        s['grip'][side]=blend(.12,.24,amount)
def apply_seat(p,s,actions,t):
    # A paired stand holds the seated pose until the stand action actually starts.
    for j,a in enumerate(actions):
        if a['kind']!='sit':continue
        b=actions[j+1] if j+1<len(actions) and actions[j+1]['kind']=='stand' and actions[j+1]['from']-a['to']<=.6 else None
        start,end=a['from'],a['to']
        stop=b['to'] if b else end
        if not start<=t<stop:continue
        sit_span=min(1.05,(end-start)*.45)
        if t<start+sit_span:
            f=clamp((t-start)/sit_span);amt=ease(f);eff=math.sin(math.pi*f)**2
            name,phase='sit','lowering'
        elif b and t>=b['from']:
            f=clamp((t-b['from'])/max(.01,b['to']-b['from']));amt=1-ease(f);eff=math.sin(math.pi*f)**2
            name,phase='stand','rising'
        elif not b and t>end-sit_span:
            f=(t-(end-sit_span))/sit_span;amt=1-ease(f);eff=math.sin(math.pi*f)**2
            name,phase='stand','rising'
        else:amt,eff,name,phase=1.,0.,'sit','seated'
        seated_pose(p,s,amt,eff);s.update(action=name,phase_name=phase,action_weight=max(amt,eff))
        return True
    return False
def apply_jump(p,s,u):
    z=s['root'][2];leg=AGES[p['age']][5]
    # Compression -> full extension -> ballistic flight -> landing compression -> recovery.
    if u<.14:
        q=u/.14;s['pose_drop']=30*leg*ease(q);phase='anticipation';arm=math.sin(math.pi*q/2)
    elif u<.26:
        q=(u-.14)/.12;s['pose_drop']=30*leg*(1-ease(q));phase='takeoff';arm=1.
    elif u<.78:
        q=(u-.26)/.52;lift=4*73*z*q*(1-q);s['air_height']=lift
        x,y,z=s['root'];s['root']=(x,y-lift,z)
        tuck=12*math.sin(math.pi*q)**2
        s['pose_drop']=tuck*leg
        for side,v in s['legs'].items():
            tx,ty=v['target'];v['target']=(tx,ty-tuck*(.75 if side==-1 else 1.))
            v['planted']=False;v['target_world']=world(s,v['target']);v['pitch']=-.15*math.sin(math.pi*q)
        phase='airborne';arm=.8+.2*math.cos(math.pi*q)
    elif u<.88:
        q=(u-.78)/.10;s['pose_drop']=27*leg*ease(q);phase='landing';arm=.6
    else:
        q=(u-.88)/.12;s['pose_drop']=27*leg*(1-ease(q));phase='recovery';arm=.6*(1-ease(q))
    s['phase_name']=phase;s['torso_lean']+=10*clamp(s['pose_drop']/30)
    for side in (-1,1):
        target=(side*58,130-24*arm)
        s['arm_targets'][side]=lerp(neutral_target(p,s,side),target,clamp(arm))
        s['finger_spread'][side]=.3+.5*arm
def prop_action(p,s,sc,a,t):
    kind=a['kind'];u=clamp((t-a['from'])/(a['to']-a['from']));point=tuple(sc['studio_prop']['point'])
    g=geometry(p,s);rest=body_point(p,s,g,neutral_target(p,s,-1))
    # Lantern stays outside torso with the wrist controlling the handle.
    hold=body_point(p,s,g,(-75,168))
    if kind=='pick':
        if u<.48:q=lerp(rest,point,ease(u/.48));grip=.1+.9*ease(u/.48)
        else:q=lerp(point,hold,ease((u-.48)/.52));grip=1.
        ph='approach-object' if u<.48 else 'lift-object'
    elif kind=='place':
        if u<.52:q=lerp(hold,point,ease(u/.52));grip=1.
        else:q=lerp(point,rest,ease((u-.52)/.48));grip=1-.9*ease((u-.52)/.48)
        ph='lower-object' if u<.52 else 'release-object'
    elif kind=='carry':q=hold;grip=1.;ph='holding-object'
    else:q=lerp(rest,point,wave_weight(t,a['from'],a['to']));grip=.18;ph='reach-object'
    s['world_arms'][-1]=q;s['grip'][-1]=grip;s['phase_name']=ph
    if kind in ('pick','place') and abs(u-(.48 if kind=='pick' else .52))<1e-7:s['contact_targets'][-1]=point
class HugSession:
    def __init__(self,owner,partner,start,end,actors,gaits,profiles):
        if end-start<1.5:raise ValueError('Hug requires at least 1.5 seconds for approach, embrace, release')
        self.ids=(owner,partner);self.start=start;self.end=end;self.span=end-start
        self.profiles=profiles;self.actors=actors
        self.roots={k:gaits[k].root(start)[0] for k in self.ids}
        self.left,self.right=sorted(self.ids,key=lambda k:self.roots[k][0])
        if self.roots[self.left][0]==self.roots[self.right][0]:raise ValueError('Hug actors require distinct initial x positions')
        # A generous head separation and mildly turned shoulders prevent the V5 face overlap.
        rs={k:52*dimensions(profiles[k])['hx']*self.roots[k][2] for k in self.ids}
        self.gap=max(95.,.90*(rs[self.left]+rs[self.right])+18.)
        self.nominal_gap=self.gap
        self.approach=.30*self.span;self.leave=.30*self.span
        self.style='full';self.fit_report={}
        self.set_gap(self.gap)
    def set_gap(self,gap):
        self.gap=gap
        center=sum(self.roots[k][0] for k in self.ids)/2
        center=clamp(center,self.gap/2+45,720-self.gap/2-45)
        self.goals={self.left:(center-self.gap/2,*self.roots[self.left][1:]),
                    self.right:(center+self.gap/2,*self.roots[self.right][1:])}
        self.paths={};self.return_paths={}
        for cid in self.ids:
            a=self.actors[cid];base=self.roots[cid];goal=self.goals[cid]
            self.paths[cid]=NaturalGait({**a,'from':base,'to':goal,'motion':'walk','arrive':1},self.approach)
            self.return_paths[cid]=NaturalGait({**a,'from':goal,'to':base,'motion':'walk','arrive':1},self.leave)
    def fit(self,base_fn):
        """Search a short deterministic set of landing stances. A side embrace is
        preferred to an impossible two-arm hug, especially for mismatched heights."""
        ts=[self.start+self.span*u for u in (.08,.16,.24,.30,.38,.50,.62,.70,.78,.86,.94)]
        bases=[{cid:base_fn(cid,t) for cid in self.ids} for t in ts]
        candidates=[]
        for offset in range(-30,46,5):
            gap=max(75.,self.nominal_gap+offset);self.set_gap(gap)
            near_error=far_error=0.;min_head=1e6;min_torso=1e6;hold_gap=[];near_hits=far_hits=0
            for t,base in zip(ts,bases):
                ss=copy.deepcopy(base);self.body(ss,t)
                a,b=self.ids;pa,pb=self.profiles[a],self.profiles[b]
                hg=ellipse_gap(head_disc(pa,ss[a]),head_disc(pb,ss[b]))
                tg=ellipse_gap(torso_disc(pa,ss[a]),torso_disc(pb,ss[b]))
                min_head=min(min_head,hg);min_torso=min(min_torso,tg)
                u=(t-self.start)/self.span
                for cid in self.ids:
                    s=ss[cid];near=(1 if cid==self.left else -1)*s['facing'];p=self.profiles[cid]
                    other=ss[s['hug_partner']];hd=head_disc(self.profiles[s['hug_partner']],other)
                    for side in (near,-near):
                        arm=arm_geometry(p,s,side);hits=segment_penetration(arm['shoulder'],arm['elbow'],hd)+segment_penetration(arm['elbow'],arm['wrist'],hd)
                        if side==near:near_hits=max(near_hits,hits)
                        else:far_hits=max(far_hits,hits)
                if .38<=u<=.62:
                    hold_gap.append(tg)
                    for cid in self.ids:
                        s=ss[cid];near=(1 if cid==self.left else -1)*s['facing'];p=self.profiles[cid]
                        near_error=max(near_error,arm_geometry(p,s,near)['reach_error'])
                        far_error=max(far_error,arm_geometry(p,s,-near)['reach_error'])
            # Face separation and a reachable near-hand contact outrank a second arm.
            # Mild silhouette overlap is intentional during an embrace, not a physics penetration claim.
            score=14*max(0,3-min_head)+10*max(0,-8-min_torso)+15*near_error+max(0,far_error-1.0)*.14
            score+=35*near_hits+.35*far_hits
            score+=.18*abs(sum(hold_gap)/max(1,len(hold_gap))-7)+.015*abs(offset)
            candidates.append((score,gap,near_error,far_error,min_head,min_torso,near_hits,far_hits))
        _,gap,near,far,hg,tg,nh,fh=min(candidates)
        self.set_gap(gap);self.style='full' if far<=1.8 and near<=1.8 and fh==0 else 'side'
        self.fit_report={'gap':gap,'near_error':near,'far_error_if_full':far,'head_gap':hg,'torso_gap':tg,'near_head_hits':nh,'far_head_hits':fh,'style':self.style}
        if near>2.5:raise ValueError('Hug contact unreachable: adjust actor staging or height')
    def active(self,t):return self.start<=t<=self.end
    def body(self,states,t):
        dt=t-self.start;u=clamp(dt/self.span);w=smooth(u,0,.30)*(1-smooth(u,.70,1))
        # Feet use separately planned approach/release steps. At rest use exact held anchors.
        for cid in self.ids:
            s=states[cid];p=self.profiles[cid]
            if dt<self.approach:kin=self.paths[cid].sample(dt);phase='approach'
            elif dt>self.span-self.leave:kin=self.return_paths[cid].sample(dt-(self.span-self.leave));phase='release'
            else:kin=self.paths[cid].sample(self.approach);phase='embrace'
            s.update(kin);s.update(action='hug',action_weight=w,phase_name=phase,hug_partner=self.right if cid==self.left else self.left)
            partner_dir=1 if cid==self.left else -1;local_dir=partner_dir*s['facing']
            s['body_width']=1-.20*w;s['head_width']=1-.12*w
            s['torso_lean']+=local_dir*8*w;s['head_shift']=-local_dir*9*w
            s['head_tilt']+=local_dir*.045*w;s['face_yaw']=local_dir*.64*w;s['gaze']=(local_dir*.72*w,s['gaze'][1]*(1-w))
            # Squeeze/release shoulder movement stays subtle. Do not replace mouth or acoustic jaw.
            s['grip']={-1:.12+.30*w,1:.12+.30*w}
            s['finger_spread']={-1:.25+.36*w,1:.25+.36*w}
        # Shorter partner receives an age-aware bend from the taller partner; no scaling identities.
        shoulder_y={cid:shoulder_point(self.profiles[cid],states[cid],1)[1] for cid in self.ids}
        tall=min(self.ids,key=shoulder_y.get);short=next(k for k in self.ids if k!=tall)
        s=states[tall];diff=max(0.,shoulder_y[short]-shoulder_y[tall]-30)
        s['pose_drop']+=min(62.,diff/s['root'][2]*.88)*w
        # Raise arms gradually after the approach begins, then release before retreat.
        reach=smooth(u,.10,.37)*(1-smooth(u,.63,.90))
        for cid in self.ids:
            s=states[cid];p=self.profiles[cid];other=s['hug_partner'];o=states[other];op=self.profiles[other]
            local_dir=(1 if cid==self.left else -1)*s['facing'];near=local_dir;far=-near
            other_dir=(1 if other==self.left else -1)*o['facing'];g=geometry(p,s);og=geometry(op,o)
            s['hug_style']=self.style
            for side in (far,near):
                if side==far and self.style=='side':
                    # Outer hand stays softly at the actor's own side; never teleports to an unreachable anchor.
                    s['arm_targets'][side]=lerp(neutral_target(p,s,side),(side*49,204),reach)
                    s['layer_arms'][side]='back';continue
                sh=shoulder_point(p,s,side,g)
                # Two anatomically distinct anchors: back/side shoulder for far hand, upper arm/chest for near hand.
                # Continuous height matching lets an adult and child meet at shoulder/waist rather than face.
                upper=body_point(op,o,og,(other_dir*25,139 if side==near else 145))[1]
                lower=body_point(op,o,og,(other_dir*25,219 if side==near else 198))[1]
                y=clamp(sh[1]+(10 if side==near else 23)*s['root'][2],min(upper,lower),max(upper,lower))
                x=body_point(op,o,og,(other_dir*(19 if side==near else 46*og['shoulders']+10),160))[0]
                anchor=(x,y)
                neutral=body_point(p,s,g,neutral_target(p,s,side))
                s['world_arms'][side]=lerp(neutral,anchor,reach)
                s['layer_arms'][side]='front' if side==near else 'back'
                # Preserve the same elbow IK branch through entry and release;
                # face clearance is checked separately, no instantaneous flip.
                s['arm_bend'][side]=side*s['facing']
                if reach>.999:s['contact_targets'][side]=anchor
        return w
class NaturalDirector(Director):
    def __init__(self,scene,rows,characters,seed,blocking=None):
        super().__init__(scene,rows,characters,seed,blocking)
        self.profiles=scene['profiles'];self.gaits={k:NaturalGait(a,scene['duration']) for k,a in self.actors.items()}
        self.hugs=[];seen=set()
        for cid,a in self.actors.items():
            for action in a.get('actions',[]):
                if action['kind']!='hug':continue
                other=action['target'];key=(tuple(sorted((cid,other))),action['from'],action['to'])
                if key in seen:continue
                seen.add(key)
                # Mutual action can be implicit, but an incompatible simultaneous action is rejected.
                for k in (cid,other):
                    act=self.actors[k]
                    if act['motion']!='idle' and action['from']<self.scene['duration']*act.get('arrive',1):
                        raise ValueError('Hug starts before partner has arrived')
                    for q in act.get('actions',[]):
                        overlap=q['from']<action['to'] and q['to']>action['from']
                        reciprocal=q['kind']=='hug' and q['target'] in (cid,other) and abs(q['from']-action['from'])<1e-8 and abs(q['to']-action['to'])<1e-8
                        if overlap and not reciprocal:raise ValueError('Hug partner has conflicting action')
                scprop=self.scene.get('studio_prop',{})
                if scprop.get('owner') in (cid,other) and scprop['pickup']<action['to'] and scprop['release']>action['from']:
                    raise ValueError('Put carried object down before hugging')
                if self.scene.get('prop',{}).get('owner') in (cid,other):raise ValueError('Hug requires free arms')
                if any(set(h.ids)&{cid,other} and h.start<action['to'] and h.end>action['from'] for h in self.hugs):raise ValueError('Conflicting hug sessions')
                h=HugSession(cid,other,action['from'],action['to'],self.actors,self.gaits,self.profiles)
                h.fit(lambda k,t:self.base(k,t,round(t*24000),SHAPES['REST'],'REST'))
                self.hugs.append(h)
    def retain_prop(self,cid,s,p):
        if self.scene.get('prop',{}).get('owner')==cid:
            # A hand holding a lantern stays outside the actor while the free arm performs.
            # Jump/wave must not drag the lantern through the chest.
            sh=geometry(p,s)['shoulders'];s['world_arms'].pop(-1,None)
            s['arm_targets'][-1]=(-78*sh,160.);s['grip'][-1]=1.
        return s
    def base(self,cid,t,sample,mouth,viseme):
        s=motion_fields(super().sample(cid,t,sample,mouth,viseme));p=self.profiles[cid];a=self.actors[cid]
        emotion=a['emotion'];posture={'sad':5,'worried':3,'happy':-2,'anger':5,'kind':1,'cry':6}.get(emotion,0)
        # Low-amplitude weight/breath coupling; no audio retiming.
        s['torso_lean']+=posture*.55
        s['head_tilt']+=math.sin(t*2.1+self.seed%7)*.016
        actions=a.get('actions',[])
        if apply_seat(p,s,actions,t):return self.retain_prop(cid,s,p)
        q=action_at(actions,t)
        if not q or q['kind']=='hug':return self.retain_prop(cid,s,p)
        start,end=q['from'],q['to'];u=clamp((t-start)/(end-start));w=wave_weight(t,start,end);kind=q['kind']
        s.update(action=kind,action_weight=w,phase_name=kind)
        if kind=='crouch':
            s['pose_drop']=44*AGES[p['age']][5]*w;s['torso_lean']+=20*w
            s['arm_targets']={side:lerp(neutral_target(p,s,side),(side*36+23,177),w) for side in (-1,1)}
        elif kind=='stand':
            # Standalone stand is a weight shift, not a fictitious seated pose.
            s['torso_lean']+=9*w;s['pose_drop']=10*w
        elif kind=='jump':apply_jump(p,s,u)
        elif kind=='wave':
            # Shoulder raises slowly; forearm oscillates in a smaller arc, separate hand spread.
            s['arm_targets'][1]=lerp(neutral_target(p,s,1),(68+8*math.sin((t-start)*10),115+9*math.cos((t-start)*10)),w)
            s['finger_spread'][1]=.22+.75*w;s['grip'][1]=.12*(1-w)
            s['head_tilt']-=.055*w
        elif kind=='turn':
            s['body_width']=1-.28*w;s['head_width']=1-.20*w
            s['head_shift']=7*w;s['face_yaw']=.88*w;s['gaze']=(.85*w,s['gaze'][1]);s['head_tilt']+=.12*w;s['torso_lean']+=9*w
        elif kind in ('reach','pick','carry','place'):prop_action(p,s,self.scene,q,t)
        return self.retain_prop(cid,s,p)
    def avoid_projection_collisions(self,states):
        keys=list(states);adjustments={k:0. for k in keys}
        # Soft head clearance before visible overlap: bounded neck translation,
        # equal/opposite in world x, leaves pelvis and planted foot anchors untouched.
        for _ in range(3):
            for i,a in enumerate(keys):
                for b in keys[i+1:]:
                    s,o=states[a],states[b]
                    if abs((s['root'][1]+s['air_height'])-(o['root'][1]+o['air_height']))>=55:continue
                    ha,hb=head_disc(self.profiles[a],s),head_disc(self.profiles[b],o)
                    gap=ellipse_gap(ha,hb)
                    if gap>=7:continue
                    direction=1 if ha[0][0]<=hb[0][0] else -1
                    span=math.dist(ha[0],hb[0]);axis=abs(ha[0][0]-hb[0][0])/max(1.,span)
                    push=min(12.,max(0.,7-gap)/max(.45,axis)*.52)
                    for cid,sgn in ((a,-direction),(b,direction)):
                        state=states[cid]
                        move=clamp(sgn*push/(state['root'][2]*state['facing']),-12-adjustments[cid],12-adjustments[cid])
                        state['head_shift']+=move;adjustments[cid]+=move
        heads={k:head_disc(self.profiles[k],s) for k,s in states.items()}
        for cid,s in states.items():
            if s.get('hug_partner'):continue
            p=self.profiles[cid];g=geometry(p,s)
            obstacles=[heads[k] for k in keys if k!=cid and abs(s['root'][1]-states[k]['root'][1])<55]
            if not obstacles:continue
            for side in (-1,1):
                # Contact constraints are not silently moved. Invalid contact
                # is reported by preflight; only free gestures are redirected.
                if side in s['contact_targets'] or (side==-1 and (s['action'] in ('reach','pick','carry','place') or self.scene.get('prop',{}).get('owner')==cid)):continue
                a=arm_geometry(p,s,side)
                def clearance(arm):
                    return min(min(segment_clearance(arm['shoulder'],arm['elbow'],h,3),segment_clearance(arm['elbow'],arm['wrist'],h,3)) for h in obstacles)
                clear=clearance(a)
                if clear>=1.16:continue
                desired=a['target'];safe=body_point(p,s,g,(side*39,207))
                # Continuous attenuation begins before contact; down-and-in gesture
                # remains expressive rather than abruptly snapping to rest.
                w=ease((1.16-clear)/.30)
                target=lerp(desired,safe,w)
                for _ in range(2):
                    q={**s,'world_arms':{**s['world_arms'],side:target}}
                    cl=clearance(arm_geometry(p,q,side))
                    if cl>=1.07:break
                    target=lerp(target,safe,ease((1.07-cl)/.20))
                s['world_arms'][side]=target
                s.setdefault('avoidance',{})[side]=w
        return states
    def scene_states(self,t,sample,timeline=None,explicit=None):
        states={}
        for cid in self.actors:
            if explicit and cid in explicit:mouth,viseme=explicit[cid]
            elif timeline is not None:_,viseme,mouth=timeline.sample(cid,sample)
            else:mouth,viseme=SHAPES['REST'],'REST'
            states[cid]=self.base(cid,t,sample,mouth,viseme)
        for h in self.hugs:
            if h.active(t):h.body(states,t)
        return self.avoid_projection_collisions(states)
    def sample(self,cid,t,sample,mouth,viseme):
        return self.scene_states(t,sample,explicit={cid:(mouth,viseme)})[cid]
def diagnostics(scene,states):
    out={'actors':{},'pairs':[]}
    for cid,s in states.items():
        p=scene['profiles'][cid];g=geometry(p,s);arms={side:arm_geometry(p,s,side) for side in (-1,1)}
        out['actors'][cid]={'leg_error':max(v['reach_error'] for v in g['legs'].values()),'support':support(s,p,g),'arms':arms,
                           'contact_errors':{side:math.dist(arms[side]['wrist'],point) for side,point in s['contact_targets'].items()}}
    keys=list(states)
    for i,a in enumerate(keys):
        for b in keys[i+1:]:
            p,q=scene['profiles'][a],scene['profiles'][b];s,t=states[a],states[b]
            out['pairs'].append({'pair':[a,b],'head_gap':ellipse_gap(head_disc(p,s),head_disc(q,t)),
                                'torso_gap':ellipse_gap(torso_disc(p,s),torso_disc(q,t)),
                                'hug':s.get('hug_partner')==b and t.get('hug_partner')==a})
    return out
