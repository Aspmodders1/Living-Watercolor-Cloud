"""Living Watercolor V14: calibrated no-stretch limb artwork, heel/toe contacts,
continuous reach and painted grasp. V13 facial acting and audio are unchanged."""
from pathlib import Path
import sys, math, argparse, json, subprocess
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.interpolate import CubicSpline, PchipInterpolator
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'hybrid-v13'))
import render_v13 as old
v12=old.v12
W,H,SR=old.W,old.H,old.SR
RES=Image.Resampling
def vec(p):return np.array(p,dtype=float)
def rot(a):return np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
def angle(a):return math.atan2(a[1],a[0])
def s(x):return old.smooth(x)
def arc(x):return math.sin(math.pi*x)**2
def poly_mask(cell,pts,f):
    return old.polygon_mask(cell.size,vec(pts)*f)
class Piece:
    """An original painted region, moved by rigid, length-preserving bone motion.
    No pinched ribbons or extrapolated vertices on a wrist or shoe."""
    def __init__(self,cell,pts,anchor,tip,f):
        self.factor=vec(f);self.src=old.masked(cell,poly_mask(cell,pts,self.factor))
        self.anchor=vec(anchor);self.tip=vec(tip)
        self.initial=angle(self.tip-self.anchor)
        self.src=self.src.convert('RGBa')
    def at(self,anchor,theta,scale=1.,axial=1.):
        # Anisotropic mapping only for short hidden joint overlap if necessary.
        f=self.factor; a=vec(anchor)
        R=rot(theta-self.initial)
        M=R@rot(self.initial)@np.diag([axial,scale])@rot(-self.initial)
        P=np.diag(f)@M@np.diag(1/f)
        inv=np.linalg.inv(P)
        offset=self.anchor*f-inv@(a*f)
        return self.src.transform(self.src.size,Image.Transform.AFFINE,tuple(np.c_[inv,offset].ravel()),RES.BICUBIC).convert('RGBA')
    def bone(self,a,b):
        # Actual joint geometry controls rotation. Never stretch skin/shoe.
        return self.at(a,angle(vec(b)-a))
def cut(cell,pts,f):return old.masked(cell,poly_mask(cell,pts,f))
def solve_joint(a,b,l1,l2,forward=1):
    d=vec(b)-a;ln=float(np.linalg.norm(d));u=d/max(ln,.001)
    x=(l1*l1-l2*l2+ln*ln)/(2*max(ln,.001))
    h=math.sqrt(max(0,l1*l1-x*x))
    return a+u*x+np.array([u[1],-u[0]])*h*forward,ln
class Tube:
    """Smooth skin transport through a rounded joint; one continuous mask.
    Inverse nearest-curve sampling has no crossing triangles or cut seams."""
    def __init__(self,cell,pts,joints,f):
        self.factor=vec(f);self.src=np.asarray(cut(cell,pts,f).convert('RGBa'),dtype=np.float32)
        self.size=cell.size;self.joints=vec(joints)
    @staticmethod
    def centerline(j):
        a,b,c=vec(j);u=(b-a)/np.linalg.norm(b-a);v=(c-b)/np.linalg.norm(c-b)
        q=min(8.,np.linalg.norm(b-a)*.28,np.linalg.norm(c-b)*.28)
        p=b-u*q;r=b+v*q
        # Extend tangent at both ends; upper end is beneath the garment.
        aa=a-u*8;cc=c+v*5
        t=np.linspace(0,1,13)[:,None]
        return np.vstack([aa+(p-aa)*np.linspace(0,1,13)[:,None],(1-t)**2*p+2*(1-t)*t*b+t*t*r,r+(cc-r)*np.linspace(0,1,13)[:,None]])[[i for i in range(39) if i not in (13,26)]]
    def pose(self,joints):
        from scipy.ndimage import map_coordinates
        src=self.centerline(self.joints);dst=self.centerline(joints);f=self.factor
        lo=np.maximum(0,np.floor((dst.min(axis=0)-23)*f).astype(int));hi=np.minimum(self.size,np.ceil((dst.max(axis=0)+23)*f).astype(int));x0,y0=lo;x1,y1=hi
        yy,xx=np.mgrid[y0:y1,x0:x1];X=xx/f[0];Y=yy/f[1]
        best=np.full(X.shape,1e10);sx=np.zeros_like(X);sy=np.zeros_like(Y);valid=np.ones(X.shape,dtype=bool)
        for i in range(len(dst)-1):
            a,b=dst[i:i+2];d=b-a;l=float(np.linalg.norm(d))
            if l<.001:continue
            u=d/l;n=vec([-u[1],u[0]])
            tx=X-a[0];ty=Y-a[1];raw=(tx*u[0]+ty*u[1])/l;t=np.clip(raw,0,1)
            ex=tx-t*d[0];ey=ty-t*d[1];dist=ex*ex+ey*ey
            use=dist<best
            off=ex*n[0]+ey*n[1];sa,sb=src[i:i+2];sd=sb-sa;su=sd/max(.001,np.linalg.norm(sd));sn=vec([-su[1],su[0]])
            sx[use]=(sa[0]+t*sd[0]+off*sn[0])[use];sy[use]=(sa[1]+t*sd[1]+off*sn[1])[use];best[use]=dist[use]
            valid[use]=True
            if i==0:valid[use]=(raw[use]>=0)
            if i==len(dst)-2:valid[use]=(raw[use]<=1)
        arr=np.stack([map_coordinates(self.src[:,:,k],[sy*f[1],sx*f[0]],order=1,mode='constant',cval=0) for k in range(4)],axis=-1)
        arr[(best>22**2)|~valid]=0
        out=Image.new('RGBa',self.size);out.paste(Image.fromarray(np.clip(arr,0,255).astype('uint8'),'RGBa'),(x0,y0));return out.convert('RGBA')
class Leg:
    def __init__(self,cell,f,hip,knee,ankle,heel,toe,upper,lower,shoe):
        self.hip,self.knee,self.ankle,self.heel,self.toe=map(vec,(hip,knee,ankle,heel,toe))
        # Use the actual contiguous pants contour, not narrow cutouts.
        pts=([(74,142),(105,145),(92,171),(81,184),(70,196),(62,199),(55,194),(50,188),(63,165)] if heel[0]<100 else [(111,142),(140,139),(145,157),(154,177),(162,194),(155,201),(145,200),(135,183),(122,165)])
        self.skin=Tube(cell,pts,[hip,knee,ankle],f)
        self.shoe=Piece(cell,shoe,heel,toe,f)
        self.l1=np.linalg.norm(self.knee-self.hip);self.l2=np.linalg.norm(self.ankle-self.knee)
        self.rel_ankle=rot(-angle(self.toe-self.heel))@(self.ankle-self.heel)
        self.span=np.linalg.norm(self.toe-self.heel)
    def pose(self,hip,heel,pitch):
        ankle=heel+rot(pitch)@self.rel_ankle
        knee,reach=solve_joint(hip,ankle,self.l1,self.l2,1)
        # Lower and upper overlap at the knee; footwear overlaps the hem of
        # the trousers, and is not deformed by the bending knee.
        out=self.skin.pose([hip,knee,ankle])
        out.alpha_composite(self.shoe.at(heel,pitch))
        return out,dict(hip=hip.tolist(),knee=knee.tolist(),ankle=ankle.tolist(),heel=heel.tolist(),toe=(heel+rot(pitch)@vec([self.span,0])).tolist(),pitch=pitch,reach_error=max(0,reach-self.l1-self.l2),shoe_scale=1.)
class Arm:
    def __init__(self,cell,f,shoulder,elbow,wrist,tip,upper,lower,hand):
        self.a,self.b,self.c,self.d=map(vec,(shoulder,elbow,wrist,tip))
        self.upper=Piece(cell,upper,self.a,self.b,f);self.lower=Piece(cell,lower,self.b,self.c,f);self.hand=Piece(cell,hand,self.c,self.d,f)
        self.l1=np.linalg.norm(self.b-self.a);self.l2=np.linalg.norm(self.c-self.b);self.ang=angle(self.d-self.c)
    def pose(self,a,b,c,pitch):
        im=self.upper.bone(a,b);im.alpha_composite(self.lower.bone(b,c));im.alpha_composite(self.hand.at(c,pitch));return im
class SideWalk:
    # 0 to 100% gait, heel contact -> load -> midstance -> push off -> swing.
    period=1.18;stance=.62;stride=85.;floor=211.
    def __init__(self,cell):
        self.cell=cell;self.factor=f=vec(cell.size)/220
        self.near=Leg(cell,f,[99,126],[79,168],[62,195],[53,207],[84,210],
           [(74,141),(103,141),(100,158),(89,176),(67,179),(66,166)],
           [(75,156),(95,168),(80,183),(69,198),(54,201),(48,195),(60,172)],
           [(55,192),(72,193),(76,200),(86,205),(87,214),(49,215),(49,204)])
        self.far=Leg(cell,f,[120,126],[137,170],[152,198],[147,210],[176,196],
           [(112,140),(140,137),(147,156),(151,177),(126,180),(115,156)],
           [(128,160),(147,159),(155,177),(161,194),(169,198),(153,210),(140,199)],
           [(145,193),(161,190),(165,194),(177,193),(180,200),(173,207),(151,215),(145,214)])
        self.neararm=Arm(cell,f,[93,68],[85,86],[77,105],[70,123],
            [(87,67),(99,69),(91,93),(80,94),(78,83)],[(81,81),(93,87),(87,100),(81,109),(70,109),(70,102)],
            [(71,100),(81,104),(80,115),(75,127),(65,128),(62,118),(65,108)])
        self.fararm=Arm(cell,f,[131,68],[136,83],[151,98],[160,108],
            [(125,66),(134,66),(141,85),(133,93),(125,79)],[(133,76),(145,82),(157,94),(158,103),(148,107),(142,96)],
            [(147,92),(156,94),(166,102),(166,112),(159,116),(150,107)])
        self.nearskin=Tube(cell,[(87,67),(99,69),(92,89),(83,107),(71,109),(68,102),(77,83)],[self.neararm.a,self.neararm.b,self.neararm.c],f)
        self.farskin=Tube(cell,[(126,66),(135,66),(142,81),(155,93),(159,103),(147,107),(135,94),(127,78)],[self.fararm.a,self.fararm.b,self.fararm.c],f)
        # Painted original shoulder and dress stay intact; occlude skin only.
        bm=poly_mask(cell,[(0,0),(220,0),(220,154),(0,154)],f)
        ma=poly_mask(cell,[(87,67),(99,69),(93,89),(84,106),(81,117),(75,128),(63,129),(61,118),(67,105),(77,83)],f)
        mb=poly_mask(cell,[(126,66),(135,66),(143,80),(155,92),(167,101),(168,113),(159,117),(147,107),(135,94),(127,78)],f)
        alpha=np.clip(np.array(bm,dtype=np.int16)-np.array(ma,dtype=np.int16)-np.array(mb,dtype=np.int16),0,255)
        rgb=np.asarray(cell.convert('RGB'),dtype=np.int16);yy=np.arange(cell.height)[:,None]/f[1]
        alpha[(rgb[:,:,1]>rgb[:,:,0]*.93)&(yy>138)]=0
        self.torso=old.masked(cell,Image.fromarray(alpha.astype('uint8')))
    def foot(self,p,span):
        trav=self.stride*self.stance
        low=110+trav/2;back=low-trav
        on=p<self.stance
        if on:
            u=p/self.stance
            pitch=math.radians(-10*(1-s(u/.18))+20*s((u-.74)/.26))
            # Plant actual contact point: heel when striking, toe when pushing.
            heel_x=low-self.stride*p+span*(1-math.cos(pitch))*(pitch>0)
            lift=0
        else:
            u=(p-self.stance)/(1-self.stance)
            pitch=math.radians(20*(1-s(u/.48))-10*s((u-.63)/.37))
            # Zero discontinuity at stance/swing and swing/stance boundaries.
            m=-self.stride*(1-self.stance)
            start=back+span*(1-math.cos(math.radians(20)));end=low
            heel_x=(2*u**3-3*u**2+1)*start+(u**3-2*u**2+u)*m+(-2*u**3+3*u**2)*end+(u**3-u**2)*m
            lift=10.5*arc(u)
        heel_y=self.floor-lift-max(0,span*math.sin(pitch))
        return vec([heel_x,heel_y]),pitch,on
    def geometry(self,t):
        p=t/self.period%1;other=(p+.5)%1
        world=self.stride*t/self.period
        # Weight rise happens through stance; shoulder and pelvis counter-rotate.
        bob=.9*math.cos(4*math.pi*(p+.07))
        torsion=1.35*math.sin(2*math.pi*(p+.10))
        # Preserve stride proportions without knee hyperextension: pelvis
        # adjusts by at most a few pixels before knees are solved.
        sa=np.array([106.+torsion,120.+bob]);sb=np.array([112.-torsion,120.+bob])
        ha,pa,ca=self.foot(other,self.far.span);hb,pb,cb=self.foot(p,self.near.span)
        for hip,heel,leg,pitch in [(sa,ha,self.far,pa),(sb,hb,self.near,pb)]:
            ank=heel+rot(pitch)@leg.rel_ankle
            if np.linalg.norm(ank-hip)>leg.l1+leg.l2-.8:
                dx=ank[0]-hip[0];allowed=math.sqrt(max(0,(leg.l1+leg.l2-.8)**2-dx*dx))
                hip[1]=max(hip[1],ank[1]-allowed)
        return p,world,bob,torsion,sa,sb,ha,hb,pa,pb,ca,cb
    def pose(self,t):
        p,world,bob,torsion,sa,sb,ha,hb,pa,pb,ca,cb=self.geometry(t)
        far,fs=self.far.pose(sa,ha,pa);near,ns=self.near.pose(sb,hb,pb)
        fs['contact']=ca;ns['contact']=cb
        def arm(a,skin,phase,shoulder):
            # Modest shoulder excursion, delayed elbow flexion and hand follow.
            q=2*math.pi*phase
            theta=math.pi/2+math.radians(14)*math.cos(q-.13)
            bend=-math.radians(12+8*(.5+.5*math.sin(q-.4)))
            b=shoulder+rot(theta)@vec([a.l1,0]);c=b+rot(theta+bend)@vec([a.l2,0])
            im=skin.pose([shoulder,b,c]);im.alpha_composite(a.hand.at(c,theta+bend+math.radians(4)*math.sin(q-.4)));return im
        # Shoulder pivots are on the original shoulder, not at the sleeve edge.
        armfar=arm(self.fararm,self.farskin,(p+.5)%1,vec([131.-torsion*.45,68.+bob]))
        armnear=arm(self.neararm,self.nearskin,p,vec([93.+torsion*.55,68.+bob]))
        out=Image.new('RGBA',self.cell.size);out.alpha_composite(far);out.alpha_composite(near);out.alpha_composite(armfar)
        # Shoulder/waist lean is a single small affine rotation about the hip;
        # subtle and continuous, no global stretch of legs.
        torso=self.torso.convert('RGBa').rotate(torsion*.48,RES.BICUBIC,center=(110*self.factor[0],130*self.factor[1])).convert('RGBA')
        out.alpha_composite(torso,(0,round(bob*self.factor[1])))
        out.alpha_composite(armnear)
        return out,dict(near_leg=ns,far_leg=fs,world_distance=world,gait_phase=p,torso_bob=bob)
class CupRig:
    """Fixed-length arm with original painted grip, independently moved
    hand/wrist and a single cup. No stretching or pointed mesh edges."""
    def __init__(self):
        ims=v12.atlas('prop',2);self.cell=im=ims[0];self.factor=f=vec(im.size)/[330,360]
        # Source arm includes the actual upper-arm/sleeve attachment.
        self.arm=Arm(im,f,[148,110],[159,128],[185,143],[216,147],
          [(143,112),(155,110),(165,124),(168,130),(160,137),(150,125)],
          [(151,121),(165,123),(179,134),(190,134),(192,148),(184,151),(169,141),(158,136)],
          [(181,133),(197,137),(211,136),(225,138),(229,150),(221,158),(204,158),(190,149),(180,146)])
        self.skin=Tube(im,[(143,112),(155,110),(165,122),(181,133),(190,134),(192,148),(182,151),(167,141),(154,133),(146,122)], [self.arm.a,self.arm.b,self.arm.c],f)
        ap=poly_mask(im,[(142,111),(155,108),(167,121),(184,130),(201,134),(229,135),(231,161),(199,162),(174,151),(153,138),(143,124)],f)
        bm=poly_mask(im,[(0,0),(165,0),(165,360),(0,360)],f)
        self.body=old.masked(im,Image.fromarray(np.clip(np.array(bm,dtype=np.int16)-np.array(ap,dtype=np.int16),0,255).astype('uint8')))
        # Table is made slightly taller, keeping its feet grounded. Cup sits
        # on reachable left part of the tabletop, not beyond the arm reach.
        prior=old.CupRig();self.table=prior.table
        tablebox=tuple(np.rint(vec([165,175,300,346])*np.tile(f,2)).astype(int))
        self.table=self.table.crop(tablebox)
        self.table=self.table.resize((self.table.width,round((346-149)*f[1])),RES.LANCZOS)
        self.tablepos=tuple(np.rint(vec([165,149])*f).astype(int))
        self.cup=prior.cup
        # Actual painted CLOSED grip from the second source pose. Donor hand
        # and cup are one rigid assembly, so fingers wrap around the cup.
        donor=v12.resize(ims[1],im.size)
        self.grip=Piece(donor,[(121,100),(128,96),(139,88),(140,78),(161,77),(161,104),(151,109),(138,110),(127,113),(122,112)],[124,107],[150,90],f)
        self.grip_off=vec([150,90])-vec([124,107])
        self.open_off=vec([203,145])-vec([185,143])
        self.cupcenter=vec([195,139])
        self.cupsize=self.cup.size
        self.take=.94;self.put=4.65
        # Hand and cup share a rigid transform; upright at table, tilts only
        # when sipping, then returns through the same actual contact point.
        self.times=[0,.30,.78,.94,1.4,1.80,2.16,2.58,3.15,3.55,3.92,4.35,4.65,4.87,5.30,5.8]
        self.wrists=np.array([[169,137],[175,143],[169,156],[169,156],[178,135],[177,110],[167,88],[138.024379,82.21637],[138.024379,82.21637],[167,88],[177,110],[178,135],[169,156],[169,156],[175,143],[169,137]],float)
        self.rotations=np.radians([0,0,0,0,0,0,-7,-28,-28,-7,0,0,0,0,0,0])
        self.wc=PchipInterpolator(self.times,self.wrists,axis=0)
        self.rr=PchipInterpolator(self.times,self.rotations)
    def pose(self,t):
        t=float(np.clip(t,0,5.8));held=self.take<=t<self.put
        roll=float(self.rr(t))
        wrist=self.wc(t)
        center=wrist+rot(roll)@self.grip_off if held else self.cupcenter
        reach=s((t-.05)/.73)*(1-s((t-4.9)/.68))
        # Small natural forward weight shift while reaching, neutral on sip.
        lean=3.0*s((t-.10)/.6)*(1-s((t-.98)/.65))+3.0*s((t-3.85)/.65)*(1-s((t-4.89)/.6))
        pivot=vec([112,205])
        # Positive screen rotation leans shoulders forward.
        leanangle=math.radians(lean);shoulder=pivot+rot(leanangle)@(self.arm.a-pivot)
        elbow,d=solve_joint(shoulder,wrist,self.arm.l1,self.arm.l2,-1)
        # Force reachable wrist if needed; no limb extension or wrist seam.
        if d>self.arm.l1+self.arm.l2-.15 or d<abs(self.arm.l1-self.arm.l2)+.2:
            wrist=shoulder+(wrist-shoulder)*np.clip(d,abs(self.arm.l1-self.arm.l2)+.2,self.arm.l1+self.arm.l2-.15)/max(d,.01)
            elbow,d=solve_joint(shoulder,wrist,self.arm.l1,self.arm.l2,-1)
        out=Image.new('RGBA',self.cell.size)
        out.alpha_composite(self.table,self.tablepos)
        body=self.body.convert('RGBa').rotate(-lean,RES.BICUBIC,center=tuple(pivot*self.factor)).convert('RGBA')
        out.alpha_composite(body)
        arm=self.skin.pose([shoulder,elbow,wrist])
        out.alpha_composite(arm)
        # Hold source hand shape and cup together; precontact open hand uses
        # rigid rotation, not tapered ribbon or arbitrary size change.
        closed=self.grip.at(wrist,self.grip.initial+roll)
        cp=self.cupcenter*self.factor
        opened=Image.new('RGBA',out.size);opened.alpha_composite(self.cup,(round(cp[0]-self.cup.width/2),round(cp[1]-self.cup.height/2)))
        hand_angle=self.arm.ang*(1-reach)+math.radians(-18)*reach
        opened.alpha_composite(self.arm.hand.at(wrist,hand_angle))
        # Blend only in the shared stationary contact pose, so the only cup
        # remains registered and finger shape closes without a hard pop.
        gripweight=s((t-.78)/.16)*(1-s((t-4.65)/.20))
        if gripweight>=.999:out.alpha_composite(closed)
        elif gripweight<=.001:out.alpha_composite(opened)
        else:out.alpha_composite(Image.blend(opened.convert('RGBa'),closed.convert('RGBa'),gripweight).convert('RGBA'))
        return out,dict(cup_center=(wrist+rot(roll)@self.grip_off).tolist() if held else center.tolist(),arm_wrist=wrist.tolist(),arm_elbow=elbow.tolist(),shoulder=shoulder.tolist(),cup_tilt_degrees=math.degrees(-roll),owner='hand' if held else 'table',cup_count=1,hand_scale=1.,table_static=True,reach_error=max(0,d-self.arm.l1-self.arm.l2))
class Engine(old.Engine):
    def __init__(self):
        super().__init__();self.side=SideWalk(self.base.side[0]);self.cup=CupRig()
    def frame(self,t):
        name,q=old.shot_at(t) if t<old.DURATION else ('speech',t-21)
        # Leave the approved face and all unchanged shots byte-for-byte alone.
        if name not in ('side','prop'):return super().frame(t)
        scene=self.base.bg.copy();st=dict(scene=name,phase=q)
        if name=='side':
            actor,gs=self.side.pose(q);st.update(gs);scale=1.38
            world=gs['world_distance']*self.side.factor[0]*scale;pan=0.0
            floor=1100;pos=(175+world-pan-110*self.side.factor[0]*scale,floor-self.side.floor*self.side.factor[1]*scale)
            st.update(root_world_x=175+world,root_screen_x=175+world-pan,camera_follow_x=pan,ground_y=floor)
        else:
            actor,gs=self.cup.pose(q);st.update(gs);scale=1.13;floor=1102
            pos=(360-actor.width*scale/2,1102-340*self.cup.factor[1]*scale)
        actor=v12.resize(actor,(round(actor.width*scale),round(actor.height*scale)))
        actor=v12.apply_light(actor,1);pos=tuple(round(x) for x in pos)
        v12.contact_shadow(scene,actor,pos,floor)
        if name=='side':
            sh=Image.new('RGBA',scene.size);d=ImageDraw.Draw(sh)
            for k in ['near_leg','far_leg']:
                leg=st[k]
                if leg['contact']:
                    sx=pos[0]+(leg['heel'][0]+leg['toe'][0])/2*self.side.factor[0]*scale
                    d.ellipse((sx-24,floor-6,sx+24,floor+5),fill=(49,36,24,65))
            scene.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
        scene.alpha_composite(actor,pos)
        cam=1.025 if name=='side' else 1.02;hw,hh=W/(2*cam),H/(2*cam)
        scene=scene.transform((W,H),Image.Transform.EXTENT,(360-hw,640-hh,360+hw,640+hh),RES.BICUBIC)
        st.update(actor_position=pos,camera_zoom=cam,shadow=True,transition='continuous',light='warm_side_key')
        return scene.convert('RGB'),st
def preview(e,out):
    times=[2,2.12,2.24,2.36,2.48,2.60,2.72,2.84,2.96,3.08,3.2,3.32,10,10.4,10.92,11.3,11.62,12.0,12.4,12.8,13.3,14.0,14.65,15.3]
    sh=Image.new('RGB',(6*180,4*335),'#ddd');d=ImageDraw.Draw(sh)
    for i,t in enumerate(times):
        im,st=e.frame(t);x=i%6*180;y=i//6*335;sh.paste(im.resize((180,320)),(x,y));d.text((x+4,y+320),str(t),fill='black')
    sh.save(out/'preview.jpg',quality=92)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);ap.add_argument('--preview',action='store_true');ap.add_argument('--fps',type=int,choices=[30,60],default=60);ap.add_argument('--focus',action='store_true');a=ap.parse_args();a.out.mkdir(exist_ok=True,parents=True);e=Engine()
    if a.preview:preview(e,a.out);return
    # Focus demo: 4 seconds side walk (two original takes), full cup sequence,
    # and the approved V13 closeup at original timing. 60 true time samples/s
    # for changed motion; V13 shots resampled at 30 to preserve acting exactly.
    ranges=[(2,4),(10,15.8),(21,24)] if a.focus else [(0,24)]
    bed=old.make_audio(a.out/'full-audio.wav',e.speech)
    import wave
    audio=np.concatenate([bed[round(l*SR):round(r*SR)] for l,r in ranges])
    with wave.open(str(a.out/'audio.wav'),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((audio*32767).astype('<i2').tobytes())
    out=a.out/'Natural-Watercolor-V14-Natural-Motion.mp4';trace=[]
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(a.fps),'-i','-','-i',str(a.out/'audio.wav'),'-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',str(out)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as ff:
        for l,r in ranges:
            prev=None
            for j in range(round((r-l)*a.fps)):
                t=l+j/a.fps;name,_=old.shot_at(t)
                if name not in ('side','prop') and a.fps==60:
                    if j%2==0 or prev is None:prev=e.frame(l+(j//2)/30)
                    im,st=prev
                else:im,st=e.frame(t)
                trace.append(dict(st,time=t,frame=len(trace)));ff.stdin.write(im.tobytes())
                if len(trace)%120==0:print(len(trace),flush=True)
        ff.stdin.close()
        if ff.wait():raise RuntimeError('ffmpeg failed')
    (a.out/'trace.json').write_text(json.dumps(trace,ensure_ascii=False));print(out)
if __name__=='__main__':main()
