"""Original watercolor actor rig: stable identity, planted IK feet, anatomical face morph."""
import math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'lip-sync'),str(ROOT/'v2')]
from story_render import Brush,color,shade,line,mix,INK
from visemes import paint_mouth
from motion import rotate,clamp,ik

def paint(im,cfg,state,seed,holding=False):
    x,y,z=state['root'];facing=state['facing'];t=state['t']
    eye,inner,smile,worry,focus,tear,_,_=state['emotion'];gx,gy=state['gaze']
    skin=color(cfg['skin']);hair=color(cfg['hair_color']);coat=color(cfg['coat']);scarf=color(cfg['scarf']);pants=color(cfg['pants'])
    def world(p):return x+facing*p[0]*z,y+(p[1]-360)*z
    def body(p):
        px,py=p
        upper=clamp((230-py)/140)
        return world((px+state['torso_lean']*upper,py+state['pelvis']+state['breath']*upper))
    def head(p):
        px,py=p
        # Upper skull stays rigid; lower jaw and chin move progressively around hinge.
        dy=state['jaw']*clamp((py-67)/34)
        xx,yy=rotate((px*(1+.011*dy),py+dy),(0,102),state['head_tilt'])
        return body((xx,yy))
    B=Brush(im,seed)
    B.oval(x,y+1,43*z,8*z,(57,62,62),46)
    b=Brush(im,seed,world)
    # Rigid articulated segments with rounded fabric and grounded boot silhouettes.
    for side in (-1,1):
        leg=state['legs'][side];hip,knee,foot=(leg[k] for k in ('hip','knee','ankle'))
        line(b,[hip,knee,foot],shade(pants,.48),18,255)
        line(b,[hip,knee,foot],pants,14,255)
        line(b,[(hip[0]-3,hip[1]+10),(knee[0]-3,knee[1]),(foot[0]-3,foot[1]-4)],mix(pants,(219,209,178),.28),1.7,130)
        fx,fy=foot
        pitch=0 if leg['planted'] else -.19*math.sin(state['phase']*math.pi)
        shp=[rotate((fx+u,fy+v),(fx,fy),pitch) for u,v in [(-10,-7),(8,-8),(15,2),(13,10),(-12,10)]]
        b.shape(shp,shade(pants,.5),INK,1.3)
        if leg['planted']:B.oval(*world((fx,fy+10)),11*z,2.5*z,(56,60,60),42)
    b=Brush(im,seed,body)
    if cfg['hair']=='braid':
        # Overlapping delayed wave follows body acceleration and weather, not a rigid head sticker.
        sw=state['wind']+state['swing']*6
        b.shape([(-42,35),(-63,63),(-48,107),(-65+sw*.6,148),(-40+sw,176),(-28,144),(-32,96),(45,76),(42,30)],hair,INK,2)
        for k in range(5):b.oval(-45+sw*(k+1)/5,115+k*8,9,8,mix(hair,(125,105,83),.2),110)
        b.shape([(-48+sw,158),(-32+sw,156),(-34+sw,168),(-46+sw,168)],scarf,INK,1.2)
    b.shape([(-25,92),(-24,118),(24,118),(22,93)],skin,INK,1.4)
    b.shape([(-28,111),(-47,135),(-52,177),(-42,234),(-3,243),(41,234),(49,180),(42,135),(25,111)],coat,INK,2.4)
    b.shape([(-42,142),(-49,181),(-39,232),(-18,238),(-29,193),(-28,149)],shade(coat,.4),None,alpha=48)
    b.shape([(21,146),(31,179),(35,227),(19,231),(18,190)],mix(coat,(238,209,169),.4),None,alpha=62)
    fold=state['swing']*4+state['breath']
    for k in (158,185,212):b.oval(2,k,2.3,2.3,shade(coat,.5),175)
    line(b,[(-28,225),(-5+fold,232),(27,230)],shade(coat,.45),1.6,145)
    hand=None;wrists=[]
    for side in (-1,1):
        shoulder=(side*41,140)
        if side==-1 and holding:
            target=(-70+state['wind']*.25,157+state['breath']*.5)
        else:
            swing=-side*state['swing']*21
            gesture=state['gesture'] if side==1 else (0,0)
            target=(side*47+swing+gesture[0],213-abs(swing)*.26+gesture[1])
        elbow,wrist=ik(shoulder,target,43,42,side)
        line(b,[shoulder,elbow,wrist],shade(coat,.42),18,255)
        line(b,[shoulder,elbow,wrist],coat,14,255)
        line(b,[(shoulder[0]-2,shoulder[1]+2),(elbow[0]-2,elbow[1]),(wrist[0]-2,wrist[1]-3)],mix(coat,(235,216,190),.28),1.4,125)
        # palm orientation and thumb, fingers flex with semantic action.
        angle=math.atan2(wrist[1]-elbow[1],wrist[0]-elbow[0])-math.pi/2
        palm=Brush(im,seed,lambda p,wrist=wrist,angle=angle:body(rotate(p,wrist,angle)))
        wx,wy=wrist;spread=clamp(abs(state['gesture'][1])/75) if side==1 else 0
        palm.oval(wx,wy,7.2,9,skin)
        for j in range(3):
            dx=(j-1)*3.2
            line(palm,[(wx+dx,wy+2),(wx+dx*(1+.4*spread),wy+6+spread*3)],shade(skin,.28),.8,145)
        palm.oval(wx-6,wy,2.6,4.6,skin)
        wrists.append(body(wrist))
        if side==-1:hand=body(wrist)
    sw=state['wind']+state['swing']*7
    b.shape([(-28,113),(20,110),(36,122),(28,137),(-22,137),(-36,128)],scarf,INK,1.7)
    b.shape([(18,129),(28,125),(47+sw*.55,153),(64+sw,162),(57+sw,184),(35,171),(21,145)],scarf,INK,1.5)
    line(b,[(30,137),(43+sw*.7,159),(57+sw,168)],mix(scarf,(233,205,156),.55),1.4,175)
    # Head rotations, lower jaw deformation, eyelids/iris tracking and independent eyebrows.
    b=Brush(im,seed,head)
    b.shape([(-48,39),(-41,16),(-18,4),(17,3),(42,16),(49,42),(46,69),(33,89),(1,102),(-29,92),(-44,70)],skin,INK,2.1)
    for cx in (-45,45):
        b.oval(cx,56,7,9,skin);line(b,[(cx-2,53),(cx+1,58)],shade(skin,.42),.8)
    b.shape([(-45,43),(-43,69),(-28,90),(0,97),(-21,86),(-33,64)],shade(skin,.4),None,alpha=42)
    for cx in (-25,25):
        b.oval(cx,72-smile*2,11+smile*2,5,(183,105,91),int(35+smile*28))
    if cfg['hair']=='short':
        b.shape([(-50,39),(-51,16),(-38,-1),(-17,-9),(13,-10),(42,4),(53,27),(47,41),(29,23),(17,35),(3,23),(-17,37),(-31,27),(-45,48)],hair,INK,2)
        line(b,[(-35,11),(-20,4),(4,1)],(140,120,96),1.5,110)
    else:
        b.shape([(-49,45),(-50,15),(-34,-4),(3,-13),(34,-2),(49,19),(48,40),(25,24),(10,19),(-9,28),(-30,39),(-42,48)],hair,INK,2)
        line(b,[(-31,12),(-10,1),(13,-3),(35,9)],(141,117,91),1.4,120)
    opening=max(.25,eye*(1-state['blink'])-.9*smile+.7*state['accent'])
    for side,cx in ((-1,-18),(1,18)):
        by=46-1.3*state['accent']
        outer=by+inner*.48;middle=by-2.5-inner*.45;inside=by-inner
        if side==-1:points=[(cx-9,outer),(cx,middle),(cx+9,inside)]
        else:points=[(cx-9,inside),(cx,middle),(cx+9,outer)]
        line(b,points,INK,1.4,225)
        if opening<1.0:
            line(b,[(cx-9,55),(cx,55-2*smile),(cx+9,55)],INK,1.2,230)
        else:
            b.shape([(cx-9,55),(cx,55-opening),(cx+9,55),(cx,55+opening*.65)],(246,231,208),INK,1.1)
            ix=cx+gx*4.0;iy=55+gy*min(opening*.35,1.8)
            pr=min(3.0,opening*.58)
            b.oval(ix,iy,2.8,pr,INK)
            if opening>2.3:b.oval(ix-.8,iy-.8,.85,.9,(255,245,220))
        if tear>.08:
            b.oval(cx+side*6,57,3.1,1.2,(218,233,231),int(100*tear))
            # gravity-driven tear streak; visible only during upset/cry emotion.
            u=(t*.55+(0.35 if side==1 else 0))%1
            ty=60+u*31;tx=cx+side*(5+u*2)
            line(b,[(cx+side*5,59),(tx,ty)],(185,210,212),1.9,int(94*tear))
            if tear>.35:b.oval(tx,ty,1.5,2.8,(220,236,230),int(180*tear*math.sin(math.pi*u)))
    line(b,[(1,57),(-2,66),(3,67)],shade(skin,.38),.9,170)
    # Reuse verified phoneme morph. Expression adjusts corners; jaw is geometry, not only inner mouth.
    paint_mouth(b,state['mouth'],worry,smile)
    return hand,z,wrists
