"""Original project character painter with a phoneme-driven mouth replacing the envelope.
Body and face design are reused unchanged from V2 for synchronized close-up shots."""
import math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'v2'))
from story_render import pose, color, shade, line, mix, Brush, INK
from visemes import paint_mouth

def paint_actor(im,actor,cfg,local,dur,mouth,seed,holding=False):
    (x,floor,z),moving,amp,swing,bob=pose(actor,local,dur);facing=actor.get('facing',1)
    skin=color(cfg['skin']);hair=color(cfg['hair_color']);coat=color(cfg['coat']);scarf=color(cfg['scarf']);pants=color(cfg['pants'])
    emotion=actor['emotion']
    upset=emotion in {'worried','sad'};happy=emotion in {'happy','kind'};curious=emotion=='curious'
    b0=Brush(im,seed);b0.oval(x,floor+4,46*z,10*z,(52,61,64),55)
    # Body-local joint transforms. The child proportions are original, stable across shots.
    def tr(p):
        px,py=p
        lean=(6 if actor['motion']=='run' and moving else 0)*(1-py/360)
        return x+facing*(px+lean)*z, floor+(py-360-bob)*z
    b=Brush(im,seed,tr)
    # arms/legs articulated around independent phase
    stride=amp*2.6*swing
    for side in (-1,1):
        hip=(side*19,222);knee=(side*20+side*stride*.47,283-amp*abs(swing)*.3)
        foot=(side*21+side*stride,345-max(0,side*swing)*amp*.8)
        # outline then pigmented fabric and boot
        line(b,[hip,knee,foot],shade(pants,.48),18,255)
        line(b,[hip,knee,foot],pants,14,255)
        line(b,[(hip[0]-3,hip[1]+11),(knee[0]-3,knee[1]),(foot[0]-3,foot[1]-5)],mix(pants,(219,209,178),.3),1.8,145)
        fx,fy=foot;b.shape([(fx-10,fy-7),(fx+8,fy-8),(fx+17,fy+3),(fx+15,fy+8),(fx-12,fy+8)],shade(pants,.5),INK,1.3)
    # back hair and face
    if cfg['hair']=='braid':
        sway=math.sin(local*3.8)*8
        b.shape([(-42,35),(-63,63),(-48,107),(-65+sway,148),(-40+sway,176),(-28,144),(-32,96),(45,76),(42,30)],hair,INK,2)
        for k in range(5):b.oval(-45+sway+k*.6,115+k*8,9,8,mix(hair,(125,105,83),.2),110)
        b.shape([(-48+sway,158),(-32+sway,156),(-34+sway,168),(-46+sway,168)],scarf,INK,1.2)
    # torso cloth and neck
    b.shape([(-25,92),(-24,118),(24,118),(22,93)],skin,INK,1.4)
    b.shape([(-28,111),(-47,135),(-52,177),(-42,234),(-3,243),(41,234),(49,180),(42,135),(25,111)],coat,INK,2.4)
    b.shape([(-42,142),(-49,181),(-39,232),(-18,238),(-29,193),(-28,149)],shade(coat,.4),None,alpha=48)
    b.shape([(21,146),(31,179),(35,227),(19,231),(18,190)],mix(coat,(238,209,169),.4),None,alpha=60)
    for k in (158,185,212):
        b.oval(2,k,2.3,2.3,shade(coat,.5),175)
    line(b,[(-28,225),(-5,232),(27,230)],shade(coat,.45),1.6,145)
    # arms, one prop hand remains fixed while walking
    hand=None
    for side in (-1,1):
        upper=(side*41,140)
        if side==-1 and holding:
            elbow=(side*64,169);wrist=(side*70,137)
        else:
            a=-side*stride*.7;elbow=(side*51+a*.5,184);wrist=(side*47+a,217)
        line(b,[upper,elbow,wrist],shade(coat,.4),18,250);line(b,[upper,elbow,wrist],coat,14,255)
        b.oval(*wrist,7.5,9,skin);line(b,[(wrist[0]-4,wrist[1]+1),(wrist[0]+3,wrist[1]+4)],shade(skin,.35),.85,145)
        if side==-1:hand=tr(wrist)
    sw=math.sin(local*4.2)*7
    b.shape([(-28,113),(20,110),(36,122),(28,137),(-22,137),(-36,128)],scarf,INK,1.7)
    b.shape([(18,129),(28,125),(47+sw,153),(64+sw,162),(57+sw,184),(35,171),(21,145)],scarf,INK,1.5)
    line(b,[(30,137),(43+sw,159),(57+sw,168)],mix(scarf,(233,205,156),.55),1.4,175)
    # skull, ears and loose organic watercolor shading
    b.shape([(-48,39),(-41,16),(-18,4),(17,3),(42,16),(49,42),(46,69),(33,89),(1,102),(-29,92),(-44,70)],skin,INK,2.1)
    for cx in (-45,45):
        b.oval(cx,56,7,9,skin);line(b,[(cx-2,53),(cx+1,58)],shade(skin,.42),.8)
    b.shape([(-45,43),(-43,69),(-28,90),(0,97),(-21,86),(-33,64)],shade(skin,.4),None,alpha=42)
    for cx in (-25,25):b.oval(cx,72,11,5,(183,105,91),45)
    if cfg['hair']=='short':
        b.shape([(-50,39),(-51,16),(-38,-1),(-17,-9),(13,-10),(42,4),(53,27),(47,41),(29,23),(17,35),(3,23),(-17,37),(-31,27),(-45,48)],hair,INK,2)
        line(b,[(-35,11),(-20,4),(4,1)],(140,120,96),1.5,110)
    else:
        b.shape([(-49,45),(-50,15),(-34,-4),(3,-13),(34,-2),(49,19),(48,40),(25,24),(10,19),(-9,28),(-30,39),(-42,48)],hair,INK,2)
        line(b,[(-31,12),(-10,1),(13,-3),(35,9)],(141,117,91),1.4,120)
    blink=max(0,1-min(abs((local+seed*.13)%3.6-1.8),.10)/.10)
    eyeh=(4.8+1.8*curious-1.4*upset)*(1-blink)+.3
    for cx in (-18,18):
        by=47+(-2 if upset and cx<0 else 1 if upset else -1)
        line(b,[(cx-9,by),(cx,by-3),(cx+9,by)],INK,1.3,225)
        b.shape([(cx-9,55),(cx,55-eyeh),(cx+9,55),(cx,55+eyeh*.65)],(246,231,208),INK,1.1)
        if eyeh>1.5:b.oval(cx+2,55,2.8,min(3,eyeh*.8),INK);b.oval(cx+1,54,1.0,1.0,(252,248,229))
    line(b,[(1,57),(-2,66),(3,67)],shade(skin,.38),.9,170)
    paint_mouth(b,mouth,upset,happy)
    return hand,z

