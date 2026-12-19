"""Original CPU-friendly watercolor settings and lighting, layered in stage coordinates."""
import random,math
from PIL import Image,ImageFilter,ImageDraw
from story_render import Brush,paint_background,tree,line,mix,shade,INK,particles
from motion import clamp,ease
from action_motion import prop_owned
LOCATIONS={'path','bridge','grove','village','room','garden','market','river'}
BASE={'room':'village','garden':'grove','market':'village','river':'bridge'}
def background(size,sc,seed):
    loc=sc['location'];base={**sc,'location':BASE.get(loc,loc)}
    im=paint_background(size,base,seed);b=Brush(im,seed);r=random.Random(seed)
    if loc=='room':
        # Perspective floor, window light, timber beams and original wall decor.
        im=Image.new('RGB',size,(223,204,178));b=Brush(im,seed)
        b.shape([(0,0),(720,0),(720,870),(0,870)],(220,195,166),None)
        b.shape([(0,850),(720,850),(720,1280),(0,1280)],(165,131,101),None)
        for i in range(9):line(b,[(360+(i-4)*30,850),((i-4)*160+360,1280)],(109,82,66),2,115)
        for y in (930,1040,1190):line(b,[(0,y),(720,y)],(117,91,73),2,110)
        b.shape([(415,180),(666,180),(666,590),(415,590)],(100,82,69),INK,3)
        b.shape([(430,195),(651,195),(651,575),(430,575)],(177,203,197),None)
        for x in (540,):line(b,[(x,197),(x,575)],(121,90,69),8,220)
        line(b,[(430,380),(651,380)],(121,90,69),8,220)
        b.shape([(430,575),(651,575),(720,1110),(120,1100)],(255,232,173),None,alpha=37)
        for x in (18,695):line(b,[(x,0),(x,850)],(127,93,71),13,205)
        b.shape([(55,390),(220,390),(220,615),(55,615)],(143,110,83),INK,3)
        b.shape([(65,400),(210,400),(210,605),(65,605)],(217,196,147),None)
        for j in range(5):tree(b,80+j*24,575,75+r.randrange(40),r)
    elif loc=='garden':
        for j in range(100):
            x=r.uniform(0,720);y=r.uniform(820,1280)
            if 160<x<560 and 920<y<1160:continue
            h=r.uniform(12,44);line(b,[(x,y),(x+4,y-h)],(79,117,80),1.7,155)
            for k in range(4):b.oval(x+4+math.cos(k*math.pi/2)*5,y-h+math.sin(k*math.pi/2)*5,5,4,r.choice([(218,147,118),(238,205,134),(173,133,163)]),160)
    elif loc=='market':
        for x in (110,350,590):
            b.shape([(x-105,680),(x+105,680),(x+90,860),(x-90,860)],(162,126,91),INK,1.5)
            for q in range(6):
                u=x-112+q*38;b.shape([(u,600),(u+38,600),(u+30,681),(u-8,681)],(175,86,69) if q%2 else (232,194,143),None)
            for q in range(8):b.oval(x-72+q*20,755+r.randint(-7,7),9,10,r.choice([(191,119,65),(124,151,84),(231,185,88)]),220)
    elif loc=='river':
        for y in range(1100,1290,29):
            for j in range(4):
                x=r.randrange(720);line(b,[(x,y),(x+r.randrange(20,85),y+3)],(189,219,211),1.7,105)
    # Reusable environmental texture; fixed seed avoids boiling detail.
    for i in range(30):
        x=r.uniform(0,720);y=r.uniform(90,800)
        b.oval(x,y,r.uniform(8,45),r.uniform(8,33),(244,219,177),r.randint(5,18))
    return im
def seat(im,sc,d,t,seed):
    b=Brush(im,seed)
    for a in sc['cast']:
        if not any(q['kind']=='sit' for q in a.get('actions',[])):continue
        x,y,z=d.gaits[a['character']].root(t)[0];seat_y=y-75*z
        b.shape([(x-62*z,seat_y),(x+62*z,seat_y),(x+64*z,seat_y+9*z),(x-64*z,seat_y+9*z)],(137,92,61),INK,2)
        for side in (-1,1):line(b,[(x+side*48*z,seat_y+9*z),(x+side*52*z,y)],(102,70,54),7)
def lighting(im,sc,t):
    w,h=im.size;overlay=Image.new('RGBA',(w,h));dr=ImageDraw.Draw(overlay)
    if sc['mood']=='storm':
        dr.rectangle((0,0,w,h),fill=(47,76,108,17))
    else:
        dr.ellipse((int(w*.06),-int(h*.25),int(w*1.35),int(h*.75)),fill=(255,220,151,23))
    overlay=overlay.filter(ImageFilter.GaussianBlur(max(2,w//7)))
    im.paste(overlay,(0,0),overlay)
