"""Procedural original character rig. Reuses V3 pose semantics, retargets anatomy and wardrobe."""
import math,sys,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'character-engine'),str(ROOT)]
from story_render import Brush,color,shade,line,mix,INK
from visemes import paint_mouth
from motion import rotate,clamp,ik
from catalog import AGES,BUILDS

# Distinct skull contours, all in a shared semantic landmark coordinate space.
FACES={
 'round':[(-48,36),(-42,14),(-19,1),(19,1),(43,14),(49,39),(47,69),(31,89),(0,101),(-31,89),(-47,69)],
 'oval':[(-43,37),(-37,11),(-17,1),(17,1),(38,12),(44,38),(41,68),(25,90),(0,104),(-25,90),(-41,68)],
 'square':[(-45,34),(-43,12),(-20,2),(20,2),(43,12),(47,35),(46,74),(31,94),(0,100),(-31,94),(-46,74)],
 'heart':[(-50,36),(-43,12),(-21,0),(20,0),(43,12),(50,36),(41,67),(22,89),(0,103),(-22,89),(-42,67)],
 'long':[(-39,36),(-36,12),(-15,0),(15,0),(36,12),(40,36),(39,70),(24,96),(0,107),(-24,96),(-39,70)],
 'diamond':[(-42,35),(-32,9),(-13,0),(13,0),(33,9),(42,35),(47,62),(25,89),(0,104),(-25,89),(-47,62)]}

def geometry(p,s):
    """Retarget fixed-length two-link legs against V3's exact ground-contact targets."""
    _,hx,hy,hip,torso,leg,shoulders=AGES[p['age']];width,waist,limb=BUILDS[p['build']]
    hip*=width;shoulders*=width
    l1,l2=64*leg,61*leg;hy0=348-124*leg
    pelvis=s['pelvis'];legs={}
    for side,v in s['legs'].items():
        point=v['target'];dx=point[0]-side*19*hip
        pelvis=max(pelvis,point[1]-hy0-math.sqrt(max(.001,(l1+l2-.5)**2-dx**2)))
    hy0+=pelvis+s.get('pose_drop',0.)
    for side,v in s['legs'].items():
        h=(side*19*hip,hy0);k,a=ik(h,v['target'],l1,l2,-side)
        legs[side]={**v,'hip':h,'knee':k,'ankle':a,'reach_error':math.dist(v['target'],a)*s['root'][2],
                    'l1':l1,'l2':l2}
    return dict(legs=legs,hip_y=hy0,hx=hx,hy=hy,hip=hip,torso=torso,leg=leg,shoulders=shoulders,width=width,waist=waist,limb=limb)

def hair_back(b,p,s,hair):
    h=p['hair'];sw=s['wind']+s['swing']*6
    if h in ('long','wavy','braid'):
        if h=='braid':
            b.shape([(-45,28),(-58,48),(-47,93),(-60+sw*.6,139),(-42+sw,180),(-27+sw,154),(-32,103),(46,66),(45,24)],hair,INK,1.8)
            for i in range(7):
                v=sw*(i+1)/7;b.oval(-44+v,113+i*8,8.5,6.8,mix(hair,(163,136,112),.23),170)
            b.shape([(-48+sw,164),(-35+sw,162),(-36+sw,170),(-47+sw,172)],(177,112,91),INK,1)
        else:
            b.shape([(-45,20),(-59,51),(-53,106),(-59+sw*.6,145),(-38+sw,169),(-20,145),(20,150),(43+sw,168),(56+sw,140),(50,91),(58,50),(42,18)],hair,INK,1.9)
            for side in (-1,1):
                line(b,[(side*46,44),(side*46,94),(side*48+sw*.7,133),(side*39+sw,154)],mix(hair,(166,137,112),.35),1.4,160)
    if h=='bun':
        b.oval(7,-6,27,24,hair);line(b,[(-13,-17),(4,-28),(24,-14)],mix(hair,(242,224,192),.32),1.5,200)
    if h=='bob':b.shape([(-45,9),(-55,37),(-56,82),(-45,106),(-28,96),(27,96),(51,104),(56,78),(51,35),(41,10)],hair,INK,1.7)

def hair_front(b,p,hair):
    h=p['hair'];light=mix(hair,(213,186,150),.34)
    if h=='bald':
        for side in (-1,1):
            x=side*42;b.shape([(x,20),(x+side*8,43),(x+side*5,65),(x-side*3,56),(x-side*4,30)],hair,INK,1)
            line(b,[(x+side*4,30),(x+side*6,45),(x+side*2,54)],light,1,180)
        return
    if h=='curly':
        b.shape([(-49,42),(-55,13),(-35,-9),(-7,-18),(28,-13),(53,5),(55,35),(34,36),(19,21),(1,30),(-15,23),(-34,33),(-44,50)],hair,INK,1.6)
        for i,(x,y,r) in enumerate([(-44,15,12),(-32,-1,15),(-9,-9,16),(12,-10,15),(34,-2,14),(46,14,12),(24,15,11),(-20,17,12)]):
            b.oval(x,y,r,r*.78,hair);line(b,[(x-r*.55,y+2),(x,y-r*.48),(x+r*.49,y+1)],light,.9,145)
        return
    if h=='short':
        pts=[(-48,41),(-51,15),(-37,-2),(-14,-11),(15,-11),(43,4),(52,25),(47,40),(31,24),(17,33),(2,22),(-16,38),(-31,28),(-43,48)]
    elif h=='side_part':
        pts=[(-46,41),(-52,14),(-34,-8),(-4,-14),(28,-10),(49,10),(48,42),(34,33),(20,18),(6,10),(-17,29),(-35,37),(-43,50)]
    elif h=='bob':
        pts=[(-50,46),(-51,16),(-34,-6),(-7,-13),(30,-8),(49,15),(51,44),(33,35),(21,28),(-3,33),(-24,30),(-43,49)]
    elif h=='bun':
        pts=[(-45,42),(-47,17),(-32,-4),(2,-11),(34,1),(47,21),(43,39),(26,21),(13,18),(-5,26),(-29,34),(-40,48)]
    elif h=='wavy':
        pts=[(-50,40),(-54,14),(-35,-9),(-18,-13),(3,-8),(21,-15),(42,-7),(54,14),(48,42),(32,30),(22,22),(4,28),(-12,20),(-31,37),(-43,47)]
    else:
        pts=[(-49,45),(-50,15),(-34,-4),(3,-13),(34,-2),(49,19),(48,40),(25,24),(10,19),(-9,28),(-30,39),(-42,48)]
    b.shape(pts,hair,INK,1.8)
    line(b,[(-31,11),(-14,2),(9,-3),(32,9)],light,1.5,170)
    line(b,[(-34,16),(-13,6),(11,3)],light,.8,140)
    if h=='side_part':line(b,[(7,9),(15,-1),(26,-5)],shade(hair,.5),1.3,210)
    if 'hairclip' in p['accessories']:
        line(b,[(-39,32),(-27,21)],(214,160,85),3.5,255);b.oval(-34,27,2.6,2.6,(246,224,182))

def clothes_pattern(b,p,coat,trim,shoulder,waist,kind,hem):
    pat=p['outfit']['pattern'];light=mix(coat,trim,.38)
    if pat=='stripe':
        for yy in (157,178,199,220):line(b,[(-29*waist,yy),(-2,yy+2),(29*waist,yy)],light,3.5,145)
    elif pat=='checks':
        for xx in (-18,-6,6,18):line(b,[(xx*shoulder,153),(xx*waist,218)],light,1.8,130)
        for yy in (157,175,193,211):line(b,[(-28*waist,yy),(28*waist,yy)],light,1.6,130)
    elif pat=='floral':
        for xx,yy in [(-17,157),(18,171),(-8,193),(18,216),(-20,229)]:
            for j in range(5):
                a=j*math.tau/5;b.oval(xx+2.8*math.cos(a),yy+2.8*math.sin(a),1.9,2,mix(trim,(236,213,181),.25),155)
            b.oval(xx,yy,1.5,1.5,shade(coat,.4),210)
    elif pat=='woven':
        for xx in (-24,-15,-6,6,15,24):line(b,[(xx,158),(xx+2,175),(xx,193)],light,1,100)
        for yy in (hem-13,hem-7):line(b,[(-32*waist,yy),(0,yy+2),(32*waist,yy)],trim,1.7,220)

def paint(im,p,s,seed=None,holding=False):
    """Return prop attachment and retargeted pose diagnostics. All drawing is deterministic."""
    seed=p['seed'] if seed is None else seed;g=geometry(p,s)
    x,y,z=s['root'];facing=s['facing'];t=s['t']
    skin=color(p['skin']);hair=color(p['hair_color']);iris=color(p['eye_color'])
    o=p['outfit'];coat=color(o['primary']);trim=color(o['secondary']);pants=color(o['bottom']);shoes=color(o['shoes'])
    age=p['age'];ear=6.7;limb=g['limb'];sw=s['wind']+s['swing']*6
    eye,inner,smile,worry,focus,tear,_,_=s['emotion'];gx,gy=s['gaze']
    def world(q):return (x+facing*q[0]*z,y+(q[1]-360)*z)
    def body(q):
        px,py=q;u=clamp((224-py)/120)
        yy=g['hip_y']+(py-224)*g['torso']+s['breath']*u
        px+=s['torso_lean']*u
        if age=='elder':px+=4*u # subtle stoop, not a caricature
        return world((px,yy))
    def head(q):
        px,py=q;dy=s['jaw']*clamp((py-67)/34)
        px*=g['hx']*(1+.011*dy);py=102+(py+dy-102)*g['hy']
        q=rotate((px,py),(0,102),s['head_tilt']+(.025 if age=='elder' else 0))
        return body(q)
    B=Brush(im,seed);jump=s.get('air_height',0.);B.oval(x,y+jump+1,41*g['width']*z*(1+jump/400),8*z,(56,61,62),int(45/(1+jump/100)))
    b=Brush(im,seed,world)
    # Feet remain at the original exact world targets; only lengths and hips change.
    leg_col=skin if o['kind']=='dress' else pants
    for side,leg in g['legs'].items():
        h,k,a=(leg[i] for i in ('hip','knee','ankle'))
        line(b,[h,k,a],shade(leg_col,.52),18*limb,255)
        line(b,[h,k,a],leg_col,14*limb,255)
        line(b,[(h[0]-3,h[1]+8),(k[0]-3,k[1]),(a[0]-3,a[1]-4)],mix(leg_col,(224,212,194),.32),1.5,140)
        fx,fy=a;pitch=0 if leg['planted'] else -.19*math.sin(math.pi*s['phase'])
        pts=[rotate((fx+u*limb,fy+v),(fx,fy),pitch) for u,v in [(-10,-7),(8,-8),(15,2),(13,10),(-12,10)]]
        b.shape(pts,shoes,INK,1.2);line(b,[(fx-7*limb,fy+7),(fx+11*limb,fy+7)],mix(shoes,(211,191,162),.42),1,190)
        if leg['planted']:B.oval(*world((fx,fy+10)),11*limb*z,2.4*z,(53,59,60),34)
    # Hair behind the shoulders; skull + eyelids on a separate transform.
    b=Brush(im,seed,head);hair_back(b,p,s,hair)
    b=Brush(im,seed,body)
    sh=g['shoulders'];wa=g['waist'];hip=g['hip'];kind=o['kind'];hem=243
    if kind in ('kurta','sari','dress'):hem={'kurta':263,'sari':302,'dress':278}[kind]
    neck=20*(.9 if age=='child' else 1.0)
    b.shape([(-neck,92),(-neck,118),(neck,118),(neck,92)],skin,INK,1.3)
    # Shape not only palette: shoulder, tapered torso, hip, hem and garment-specific silhouette.
    lower=42*hip+(13 if kind in ('sari','dress') else 0)
    b.shape([(-24*sh,112),(-46*sh,137),(-40*wa,178),(-42*hip,223),(-lower+sw*.20,hem-5),(-3,hem+2),(lower+sw*.32,hem-5),(42*hip,223),(40*wa,178),(46*sh,137),(24*sh,112)],coat,INK,2.0)
    b.shape([(-42*sh,145),(-38*wa,179),(-39*hip,222),(-lower+sw*.2,hem-7),(-18,hem-1),(-25*wa,191),(-22*sh,147)],shade(coat,.42),None,alpha=70)
    b.shape([(16*sh,145),(29*wa,176),(33*hip,223),(22,hem-8),(11,218),(13,173)],mix(coat,(241,215,181),.4),None,alpha=64)
    clothes_pattern(b,p,coat,trim,sh,wa,kind,hem)
    if kind in ('coat','jacket','shirt','kurta','vest'):
        line(b,[(0,119),(0,170),(2,220)],shade(coat,.52),1.15,185)
        for yy in (140,165,190,215):b.oval(3,yy,2.0,2.0,shade(coat,.55),225)
        if kind in ('coat','jacket'):
            for side in (-1,1):line(b,[(side*21,195),(side*35,193),(side*31,211)],trim,1.4,180)
        if kind=='shirt':
            b.shape([(-20,114),(-1,128),(-14,137),(-23,120)],trim,INK,.8)
            b.shape([(20,114),(1,128),(14,137),(23,120)],trim,INK,.8)
        if kind=='vest':
            b.shape([(-19,111),(0,141),(19,111),(14,123),(0,150),(-14,123)],trim,INK,.8)
    elif kind=='sweater':
        for yy in (hem-13,hem-9,hem-5):line(b,[(-32*wa,yy),(32*wa,yy)],shade(coat,.35),1.2,170)
    elif kind=='dress':
        line(b,[(-34*wa,187),(35*wa,187)],trim,5,230)
        b.oval(0,187,4,3,mix(trim,(243,221,184),.3))
    elif kind=='sari':
        # Layered pleats and bordered pallu, original stylized rendering.
        for xx in (-22,-13,-4,6,15,24):line(b,[(xx*.5,198),(xx+sw*.3,hem-12)],shade(coat,.48),1.45,140)
        b.shape([(-24*sh,117),(-7,114),(38*hip,196),(39,218),(19,226),(-37*sh,135)],trim,INK,1.15)
        line(b,[(-16,123),(1,151),(34,205)],mix(coat,(237,212,179),.25),2.5,200)
    hand=None;wrists=[];arm_geom=[]
    # Shoulders, elbows and wrist IK adapt to the build and the different shoulder width.
    for side in (-1,1):
        shoulder=(side*41*sh,140)
        if side==-1 and holding:target=(-70*sh+sw*.16,157+s['breath']*.5)
        else:
            swing=-side*s['swing']*21;ges=s['gesture'] if side==1 else (0,0)
            target=(side*47*sh+swing+ges[0],213-abs(swing)*.26+ges[1])
        target=(*s.get('arm_targets',{}).get(side,target),)
        elbow,wrist=ik(shoulder,target,43,42,side)
        sleeve=trim if kind=='vest' else coat
        if kind=='shirt':
            line(b,[shoulder,elbow],shade(sleeve,.45),18*limb,255);line(b,[shoulder,elbow],sleeve,14*limb,255)
            line(b,[elbow,wrist],shade(skin,.45),13*limb,255);line(b,[elbow,wrist],skin,10*limb,255)
        else:
            line(b,[shoulder,elbow,wrist],shade(sleeve,.42),18*limb,255);line(b,[shoulder,elbow,wrist],sleeve,14*limb,255)
            line(b,[(shoulder[0]-2,shoulder[1]+2),(elbow[0]-2,elbow[1]),(wrist[0]-2,wrist[1]-3)],mix(sleeve,(236,213,182),.27),1.5,140)
        angle=math.atan2(wrist[1]-elbow[1],wrist[0]-elbow[0])-math.pi/2
        palm=Brush(im,seed,lambda q,wrist=wrist,angle=angle:body(rotate(q,wrist,angle)))
        wx,wy=wrist;spread=clamp(abs(s['gesture'][1])/75) if side==1 else 0
        palm.oval(wx,wy,7.4*limb,9*limb,skin)
        for j in range(3):
            dx=(j-1)*3.2*limb;line(palm,[(wx+dx,wy+1),(wx+dx*(1+.4*spread),wy+limb*(6+spread*3))],shade(skin,.32),.8,160)
        palm.oval(wx-6*limb,wy,2.6*limb,4.6*limb,skin)
        wrists.append(body(wrist));arm_geom.append((shoulder,elbow,wrist))
        if side==-1:hand=body(wrist)
    if o['neckwear']=='scarf':
        b.shape([(-24*sh,111),(20*sh,110),(36*sh,122),(27*sh,137),(-21*sh,137),(-35*sh,128)],trim,INK,1.4)
        b.shape([(17*sh,129),(28*sh,125),(44*sh+sw*.55,154),(59*sh+sw,164),(54*sh+sw,184),(34*sh,172),(21*sh,145)],trim,INK,1.3)
        line(b,[(29*sh,137),(43*sh+sw*.7,160),(54*sh+sw,172)],mix(trim,(237,211,168),.55),1.25,205)
    elif o['neckwear']=='dupatta' and kind!='sari':
        b.shape([(-26*sh,116),(-10,116),(20*sh,159),(53*sh+sw,213),(39*sh+sw,235),(10,199),(-15,148)],trim,INK,1.3,230)
        line(b,[(-15,121),(12,170),(45*sh+sw,222)],mix(trim,(246,223,187),.55),2,185)
    b=Brush(im,seed,head);f=FACES[p['face']]
    b.shape(f,skin,INK,1.9)
    for side in (-1,1):
        cx=side*44
        b.oval(cx,56,ear,9,skin);line(b,[(cx-side*2,52),(cx+side*1,58),(cx-side,62)],shade(skin,.44),.9,170)
        if 'earrings' in p['accessories']:
            b.oval(cx,66,2.5,2.6,(218,177,86),250);b.oval(cx,70,1.8,3.7,(226,199,126))
    b.shape([f[0],(-42,67),(-28,90),(0,98),(-20,86),(-33,64)],shade(skin,.4),None,alpha=50)
    for cx in (-25,25):
        b.oval(cx,72-smile*2,10+smile*2,5,(181,102,92),int(30+smile*35))
    if 'freckles' in p['accessories']:
        for xx,yy in [(-29,68),(-23,66),(-18,70),(18,70),(24,66),(29,68)]:
            b.oval(xx,yy,.9,.85,shade(skin,.55),185)
    hair_front(b,p,hair)
    fh=p['facial_hair']
    if fh in ('beard','stubble'):
        c=hair if fh=='beard' else shade(skin,.55)
        b.shape([(-41,68),(-31,77),(-17,86),(0,91),(17,86),(31,77),(41,68),(32,93),(0,104),(-32,93)],c,None,alpha=230 if fh=='beard' else 115)
        for i in range(-3,4):line(b,[(i*5,90),(i*4,98)],mix(c,skin,.26),.8,130)
    opening=max(.25,eye*(1-s['blink'])-.9*smile+.7*s['accent'])
    eye_width,eye_height,sep={'round':(9.1,1.10,17.6),'almond':(10.1,.93,18.5),'soft':(9.5,.80,17.3),'narrow':(9.7,.69,18.7)}[p['eyes']]
    if age=='elder':opening*=.83
    opening*=eye_height
    bw={'fine':.95,'soft':1.35,'straight':1.6,'thick':2.25}[p['brows']]
    for side in (-1,1):
        cx=side*sep;by=45-1.2*s['accent'];outer=by+inner*.5;inside=by-inner;mid=by-(1.2 if p['brows']=='straight' else 2.8)-inner*.42
        pts=[(cx-side*eye_width,inside),(cx,mid),(cx+side*eye_width,outer)]
        line(b,pts,shade(hair,.42),bw,225)
        if opening<1.0:line(b,[(cx-eye_width,55),(cx,55-2*smile),(cx+eye_width,55)],INK,1.3,235)
        else:
            b.shape([(cx-eye_width,55),(cx,55-opening),(cx+eye_width,55),(cx,55+opening*.63)],(249,234,213),INK,1.05)
            ix=cx+gx*4.0;iy=55+gy*min(opening*.35,1.75)
            b.oval(ix,iy,2.9,min(3.0,opening*.60),iris);b.oval(ix,iy,1.5,min(1.8,opening*.52),INK)
            if opening>2.2:b.oval(ix-.8,iy-.8,.85,.85,(255,247,226))
        if age=='elder':
            line(b,[(cx-eye_width*.7,61),(cx,63),(cx+eye_width*.7,61)],shade(skin,.35),.85,130)
            line(b,[(cx+side*9,57),(cx+side*15,61)],shade(skin,.35),.8,130)
        if tear>.08:
            b.oval(cx+side*6,57,3,1.1,(216,235,231),int(100*tear))
            u=(t*.55+(.35 if side==1 else 0))%1;ty=60+u*29;tx=cx+side*(5+u*2)
            line(b,[(cx+side*5,59),(tx,ty)],(188,217,216),1.6,int(100*tear))
            if tear>.35:b.oval(tx,ty,1.5,2.6,(220,237,231),int(175*tear*math.sin(math.pi*u)))
    nose=p['nose']
    ns={'button':[(0,60),(-2,66),(3,67)],'straight':[(2,54),(-1,65),(-2,68),(4,68)],
        'wide':[(0,56),(-4,66),(-5,69),(0,70),(5,69)],'arched':[(0,54),(2,61),(-2,68),(4,69)]}[nose]
    line(b,ns,shade(skin,.4),1.05,185)
    if age=='elder':
        line(b,[(-13,35),(0,33),(13,35)],shade(skin,.35),.85,125)
        line(b,[(-28,76),(-22,84)],shade(skin,.4),.85,160);line(b,[(28,76),(22,84)],shade(skin,.4),.85,160)
    if 'bindi' in p['accessories']:b.oval(0,42,2.2,2.7,(159,63,64),230)
    if fh in ('moustache','beard'):
        b.shape([(-1,71),(-7,71),(-17,75),(-10,76),(0,74),(10,76),(17,75),(7,71),(1,71)],hair,None,alpha=230)
    # Mouth remains the established independent acoustic viseme layer. The beard never covers it.
    # V3 corner offsets are in screen coordinates (positive y downward).
    # Reverse the expression amount at this adapter, so joy raises corners and worry lowers them.
    paint_mouth(b,s['mouth'],smile,worry)
    if 'round_glasses' in p['accessories'] or 'square_glasses' in p['accessories']:
        round_= 'round_glasses' in p['accessories']
        for side in (-1,1):
            cx=side*sep;rx=12.1;ry=8.3
            if round_:pts=[(cx+rx*math.cos(i*math.tau/24),55+ry*math.sin(i*math.tau/24)) for i in range(24)]
            else:pts=[(cx-rx,48),(cx+rx,48),(cx+rx,62),(cx-rx,62)]
            b.stroke(pts,(90,74,63),1.65,235,rough=False,closed=True)
            line(b,[(cx+side*rx,53),(side*43,52)],(90,74,63),1.45,220)
        line(b,[(-sep+12,54),(0,51),(sep-12,54)],(90,74,63),1.4,225)
    g['arms']=arm_geom
    return hand,z,wrists,g
