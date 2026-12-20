"""Original two-head/one-body watercolor rig for Priya and Payal.
The two V9 speaker tracks drive independent heads. A single shared body owns
both legs, both arms and all props. No separate overlapping bodies."""
import math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from story_render import Brush,color,shade,line,mix,INK
from natural_rig import hair_back,hair_front,FACES
from visemes import paint_mouth
from motion import clamp,ease
from framing import CameraTrack,viewport,center,merge,clipped,bounds
import render_v8
import soundstage
from pathlib import Path
ORIGINAL_STAGE=render_v8.paint_stage
ORIGINAL_FRAME=render_v8.render_frame
ORIGINAL_BACKGROUND=render_v8.background
ORIGINAL_AMBIENCE=soundstage.ambience
ORIGINAL_EVENT_PLAN=soundstage.event_plan
ORIGINAL_EFFECT=soundstage.effect
SKIN=(202,151,117);DRESS=(161,101,100);TRIM=(216,177,119);PANTS=(104,123,122)
# Fixed shot-specific blocking, persistent identities and one physical skeleton.
PLAN=[
 ('hook','suspense','wonder','worried'),
 ('village','joy','happy','happy'),
 ('brush','joy','happy','happy'),
 ('nails','joy','happy','happy'),
 ('garden','warm','happy','happy'),
 ('savings','emotional','worried','worried'),
 ('clinic','hope','wonder','worried'),
 ('dream','hope','happy','worried'),
 ('priya','hope','curious','worried'),
 ('payal','emotional','worried','sad'),
]
def twin_ids(sc):
    return {p['name']:cid for cid,p in sc['profiles'].items() if p['name'] in ('प्रिया','पायल')}
def shot(sc):return sc.get('episode_pose','village')
def rig_transform(sc,t):
    a=shot(sc);duration=sc['duration'];u=t/max(.01,duration)
    x=224 if a=='clinic' else 360
    k=.84 if a=='clinic' else 1.
    walk=a in ('village','garden')
    if walk:x+=24*math.sin(math.pi*2*u-.8)
    sway=2.5*math.sin(t*1.5);breathe=2*math.sin(t*2.5)
    return x+sway,1100+breathe,k
def face(im,p,s,x,y,k,tilt):
    co=SKIN;hair=color(p['hair_color']);iris=color(p['eye_color'])
    a=tilt;c=math.cos(a);sn=math.sin(a)
    def tr(q):
        xx,yy=q;yy-=52
        return x+k*(xx*c-yy*sn),y+k*(xx*sn+yy*c)
    b=Brush(im,p['seed'],tr);hair_back(b,p,s,hair)
    f=FACES[p['face']]
    b.shape(f,co,INK,1.8)
    for side in (-1,1):
        b.oval(side*43,56,6.2,9,co)
        b.stroke([(side*42,52),(side*46,56),(side*43,61)],shade(co,.44),1.1,175)
        b.oval(side*44,67,2.7,3.7,TRIM,240)
    b.shape([(-42,45),(-41,67),(-26,88),(0,100),(-20,86),(-31,64)],shade(co,.4),None,alpha=48)
    eye,inner,smile,worry,focus,tear,_,_=s['emotion'];gx,gy=s['gaze']
    for side in (-1,1):b.oval(side*25,72,10,5,(177,93,85),int(30+smile*45))
    hair_front(b,p,hair)
    opening=max(.22,eye*(1-s['blink'])-.65*smile)
    for side in (-1,1):
        cx=side*18
        line(b,[(cx-side*11,44-inner),(cx,40-inner*.35),(cx+side*11,44+inner*.3)],shade(hair,.3),1.6,240)
        if opening<.9:
            line(b,[(cx-10,55),(cx,54-smile*1.2),(cx+10,55)],INK,1.4,245)
        else:
            b.shape([(cx-10,55),(cx,55-opening),(cx+10,55),(cx,55+opening*.65)],(249,231,211),INK,1.)
            ix=cx+clamp(gx,-1,1)*3.;iy=55+clamp(gy,-1,1)*1.5
            b.oval(ix,iy,3.3,min(3.6,opening*.7),iris);b.oval(ix,iy,1.7,min(2.,opening*.5),INK)
            if opening>2:b.oval(ix-.9,iy-.8,.95,.85,(255,250,228))
        if tear>.15:
            b.oval(cx+side*5,58,2.8,1.2,(216,230,224),150)
            b.stroke([(cx+side*5,61),(cx+side*6,68),(cx+side*8,78)],(197,223,222),1.4,int(tear*180))
    line(b,[(1,58),(-2,66),(3,68)],shade(co,.4),1.2,180)
    paint_mouth(b,s['mouth'],smile,worry)
    return tr((0,79))
def hand(b,p,side,nail=None):
    x,y=p;b.oval(x,y,13,10,SKIN)
    for i in range(4):
        u=(i-1.5)*4
        line(b,[(x+u,y),(x+u+side*3,y+12-abs(u)*.2)],SKIN,5,255)
        if nail:b.oval(x+u+side*3,y+10-abs(u)*.2,1.9,2.7,nail,235)
    b.oval(x-side*10,y+4,5,6,SKIN)
def limb(b,p,q,r,side):
    line(b,[p,q],shade(DRESS,.42),28,255);line(b,[p,q],DRESS,24,255)
    line(b,[q,r],shade(SKIN,.4),20,255);line(b,[q,r],SKIN,16,255)
    line(b,[(q[0]-2,q[1]),(r[0]-2,r[1])],mix(SKIN,(242,215,180),.32),2,150)
def paint_twins(im,sc,states,t):
    ids=twin_ids(sc);assert len(ids)==2
    a=shot(sc);x,y,k=rig_transform(sc,t);seated=a=='nails'
    bob=24 if seated else 0;shift=65 if seated else 0
    def tr(q):return x+k*q[0],y+k*(q[1]+shift)
    b=Brush(im,108,tr);floor=Brush(im,108)
    floor.oval(x,y+1,116*k,14*k,(55,62,61),45)
    if seated:
        b.shape([(-102,-173),(102,-173),(102,-151),(-102,-151)],(139,99,70),INK,2)
        for side in (-1,1):line(b,[(side*81,-151),(side*88,-64)],(110,81,59),11,245)
    phase=math.sin(t*3.5) if a in ('village','garden') else 0.
    # Exactly two physical legs and grounded shoes.
    for side in (-1,1):
        step=side*phase
        hip=(side*52,-218);knee=(side*(75 if seated else 42)+step*7,-127 if not seated else -117)
        ankle=(side*(76 if seated else 41)+step*12,-76 if seated else -14-6*max(0,step))
        line(b,[hip,knee,ankle],shade(PANTS,.35),39,255);line(b,[hip,knee,ankle],PANTS,33,255)
        line(b,[(hip[0]-7,hip[1]),(knee[0]-6,knee[1]),(ankle[0]-6,ankle[1])],(153,163,149),2,145)
        fx,fy=ankle
        if seated:
            b.oval(fx,fy+10,21,13,SKIN)
            for j in range(4):b.oval(fx+(j-1.5)*7,fy+15,3,2.3,(167,80,96) if side<0 else (67,121,163))
        else:
            b.shape([(fx-20,fy-8),(fx+18,fy-8),(fx+24,fy+9),(fx-20,fy+10)],(87,65,57),INK,1.6)
    # Both necks connect to one unbroken shoulder/chest contour.
    for side in (-1,1):
        b.shape([(side*90-25,-436),(side*90+25,-436),(side*90+21,-383),(side*90-21,-383)],SKIN,INK,1.4)
    b.shape([(-116,-397),(-141,-350),(-108,-308),(-86,-258),(-107,-183),(0,-171),(107,-183),(86,-258),(108,-308),(141,-350),(116,-397),(63,-393),(0,-374),(-63,-393)],DRESS,INK,2.6)
    b.shape([(-110,-377),(-115,-320),(-89,-270),(-102,-186),(-50,-177),(-49,-263),(-64,-335)],shade(DRESS,.35),None,alpha=76)
    b.shape([(40,-385),(82,-365),(88,-300),(65,-229),(67,-184),(15,-178),(39,-258)],mix(DRESS,(242,209,181),.3),None,alpha=67)
    # Shared kurta embroidery and visibly worn, modest cloth.
    line(b,[(-113,-389),(-64,-383),(0,-361),(64,-383),(113,-389)],TRIM,5,235)
    line(b,[(-98,-190),(0,-179),(98,-190)],TRIM,4,220)
    for xx,yy in [(-60,-337),(48,-339),(-20,-309),(55,-270),(-50,-251),(0,-215)]:
        for j in range(5):
            theta=j*math.tau/5;b.oval(xx+4*math.cos(theta),yy+4*math.sin(theta),2.5,2.9,TRIM,180)
        b.oval(xx,yy,1.4,1.4,shade(DRESS,.5))
    # Pair of outer arms. Props and gesture target the correct sister.
    wrists={}
    for side,name in [(-1,'प्रिया'),(1,'पायल')]:
        st=states[ids[name]];sh=(side*119,-355);el=(side*151,-284);wr=(side*125,-220)
        if a=='brush':
            el=(side*163,-342);wr=(side*119,-455+5*math.sin(t*10+side))
            if side==1 and .52<t/sc['duration']<.72:wr=(side*197,-294+4*math.sin(t*7))
        elif seated:
            el=(side*146,-271);wr=(side*49,-128+3*math.sin(t*5+side))
        elif a in ('priya','payal','dream','cliff','hook','clinic'):
            active=st['viseme']!='REST';amount=.45+.55*math.sin(t*1.8+side)**2
            el=(side*153,-309)
            if active or a=='dream':wr=(side*(119+24*amount),-320-25*amount)
            elif a in ('payal','cliff','hook'):wr=(side*(39 if side<0 else 66),-306+(17 if side>0 else 0)+3*math.sin(t*2))
        elif a in ('village','garden'):wr=(side*(134+12*phase),-217+side*phase*14)
        limb(b,sh,el,wr,side)
        hand(b,wr,side,(170,65,80) if side<0 else (63,109,151) if seated else None)
        wrists[name]=tr(wr)
        if a=='brush':
            wx,wy=wr;tip=(side*90,-467+5*math.sin(t*10+side))
            line(b,[(wx,wy),tip],(198,94,88) if side<0 else (81,143,149),6,255)
            b.oval(tip[0],tip[1],5,3,(245,232,210),245)
        elif seated:
            wx,wy=wr;line(b,[(wx,wy),(wx-side*12,wy+16)],(151,74,86) if side<0 else (56,108,145),3.4,255)
    mouths={}
    for side,name in [(-1,'प्रिया'),(1,'पायल')]:
        st=states[ids[name]];p=sc['profiles'][ids[name]]
        hx,hy=tr((side*90,-502))
        tilt=(.045*side+math.sin(t*1.9+side)*.025)
        if a in ('priya','payal','cliff','dream'):tilt+=side*-.05
        mouths[name]=face(im,p,st,hx,hy,k*1.66,tilt)
    # Personal objects are separate and remain at ground/room coordinates.
    if a=='nails':
        for side,c in [(-1,(166,68,85)),(1,(61,112,157))]:
            b.shape([(side*145-10,-87),(side*145+10,-87),(side*145+10,-59),(side*145-10,-59)],c,INK,1.3)
            b.shape([(side*145-6,-96),(side*145+6,-96),(side*145+6,-86),(side*145-6,-86)],(75,60,56),INK,1)
    return {ids[name]:v for name,v in wrists.items()}
def paint_stage(im,sc,d,t,center,timeline,seed,states=None):
    states=d.scene_states(t,center,timeline) if states is None else states
    ids=twin_ids(sc)
    if not ids:return ORIGINAL_STAGE(im,sc,d,t,center,timeline,seed,states)
    assert len(ids)==2
    other={cid:s for cid,s in states.items() if cid not in ids.values()}
    _,hands,err=ORIGINAL_STAGE(im,sc,d,t,center,timeline,seed,other)
    hands.update(paint_twins(im,sc,states,t))
    return states,hands,err
def background(size,sc,seed):
    im=ORIGINAL_BACKGROUND(size,sc,seed);b=Brush(im,seed);a=shot(sc)
    if a=='brush':
        b.shape([(552,820),(689,820),(678,1009),(560,1009)],(137,157,155),INK,2)
        b.oval(620,818,78,22,(212,225,213));b.oval(620,818,63,13,(109,150,150))
        line(b,[(650,811),(650,763),(625,763),(625,779)],(113,123,124),10,250)
        line(b,[(650,787),(675,787)],(102,119,118),7,230)
    if a=='savings':
        # Table, cloth pouch and coins explain the family's savings visually.
        b.shape([(255,898),(465,898),(478,915),(246,915)],(132,94,66),INK,2)
        for xx in (265,453):line(b,[(xx,913),(xx,1100)],(108,76,54),11,240)
        b.shape([(302,876),(328,857),(355,879),(355,899),(300,899)],(116,129,105),INK,1.5)
        for xx,yy in [(377,888),(390,901),(415,890),(433,902),(399,879)]:b.oval(xx,yy,8,3.7,(206,170,93),250)
    if a=='clinic':
        b.shape([(0,75),(720,75),(720,834),(0,834)],(208,223,214),None)
        b.shape([(42,225),(202,225),(202,543),(42,543)],(246,239,217),INK,2)
        for y in (380,400,420,440):line(b,[(65,y),(178,y)],(124,144,140),3,160)
        b.shape([(110,278),(135,278),(135,308),(163,308),(163,332),(135,332),(135,359),(110,359),(110,332),(82,332),(82,308),(110,308)],(161,87,85),None)
        b.shape([(452,320),(688,320),(688,572),(452,572)],(93,115,115),INK,2.4)
        b.shape([(469,338),(671,338),(671,554),(469,554)],(54,78,83),None)
        for yy in range(378,531,21):
            line(b,[(490,yy),(524,yy),(544,yy-8),(577,yy),(646,yy)],(162,208,192),2,140)
    return im
class TwinCamera(CameraTrack):
    def __init__(self,sc,d,timeline=None,hz=24):
        self.twins=twin_ids(sc)
        if not self.twins:
            super().__init__(sc,d,timeline,hz);return
        self.sc=sc;self.d=d;self.timeline=timeline;self.physical=True
        # Conservative bounds of actual shared geometry, inclusive of separate prop/doctor.
        a=shot(sc)
        self.protected=(24,435,694,1130) if a=='clinic' else ((125,430,704,1130) if a=='brush' else (155,413,565,1138))
        self.full=self.protected;self.mid=self.protected
    def at(self,t):
        if not self.twins:return super().at(t)
        a=shot(self.sc);u=ease(t/max(.01,self.sc['duration']));cx,cy=center(self.protected)
        start,end=(1.03,1.08) if a=='clinic' else ((1.1,1.17) if a=='brush' else (1.40,1.60))
        # Emotional dialogue frames both heads; all shared limbs remain protected.
        if a in ('hook','priya','payal','cliff','dream'):start,end=1.48,1.65
        return viewport(cx,cy,start+(end-start)*u,self.protected),'shared-twin-wide' if a in ('brush','nails','clinic') else 'shared-twin-medium'
    def audit(self,hz=30):
        if not self.twins:return super().audit(hz)
        worst=0;count=0
        for t in np.linspace(0,self.sc['duration'],max(2,math.ceil(self.sc['duration']*hz)+1)):
            v,_=self.at(t);b=self.protected;worst=max(worst,v[0]-b[0],v[1]-b[1],b[2]-v[2],b[3]-v[3]);count+=1
        return {'status':'PASS' if worst<.1 else 'FAIL','samples':count,'max_protected_crop_world':round(max(0,worst),5),'bounds_source':'shared rig conservative envelope','bounds':list(self.protected)}
def ambience(sc,n,seed):
    x=ORIGINAL_AMBIENCE(sc,n,seed);t=np.arange(n,dtype=np.float32)/soundstage.RATE
    kind=sc.get('episode_music','warm')
    notes={'joy':[261.63,329.63,392.,523.25],'warm':[196.,261.63,329.63,392.],'hope':[220.,277.18,329.63,440.],'emotional':[220.,261.63,329.63,349.23],'suspense':[146.83,155.56,220.,233.08]}[kind]
    # Original plucked motif and gentle sustained tones, with slower/low suspense voicing.
    beat=.53 if kind=='joy' else .88 if kind in ('hope','warm') else 1.14
    for j,st in enumerate(np.arange(.06,n/soundstage.RATE,beat)):
        i=round(st*soundstage.RATE);nn=min(n-i,round(soundstage.RATE*1.5));u=np.arange(nn,dtype=np.float32)/soundstage.RATE
        f=notes[(j*3+j//4)%len(notes)];env=(1-np.exp(-u/.025))*np.exp(-u/(.34 if kind=='joy' else .57))
        x[i:i+nn]+=.011*env*(np.sin(2*np.pi*f*u)+.18*np.sin(2*np.pi*f*2*u))
    if kind=='suspense':
        x+=.005*(.5+.5*np.sin(2*np.pi*.8*t)**2)*np.sin(2*np.pi*73.42*t)
    fade=min(n//2,round(.18*soundstage.RATE))
    if fade:
        ramp=np.linspace(0,1,fade,dtype=np.float32);x[:fade]*=ramp;x[-fade:]*=ramp[::-1]
    return x
def event_plan(sc,d):
    ev=ORIGINAL_EVENT_PLAN(sc,d);a=shot(sc);dur=sc['duration']
    times={'brush':[('brush-rustle',.09),('brush-rustle',.28),('water',.63)],'nails':[('polish',.32),('polish',.68)],'savings':[('coin',.47),('coin',.53)],'cliff':[('sting',.85)],'payal':[('sting',.78)],'hook':[('sting',.06)]}.get(a,[])
    for kind,portion in times:
        t=dur*portion;ev.append({'kind':kind,'scene':sc['id'],'actor':'prop','sample':round(t*soundstage.RATE),'seconds':round(t,5),'source':'episode-art-direction'})
    return sorted(ev,key=lambda e:e['sample'])
def effect(e,loc,seed):
    kind=e['kind']
    if kind not in ('brush-rustle','water','polish','coin','sting'):return ORIGINAL_EFFECT(e,loc,seed)
    rate=soundstage.RATE;r=soundstage.rng_for(seed,kind,e['sample']);length={'brush-rustle':.56,'water':1.1,'polish':.18,'coin':.28,'sting':.7}[kind];n=round(length*rate);t=np.arange(n,dtype=np.float32)/rate
    if kind in ('brush-rustle','water'):
        x=.018*soundstage.filtered(r,n,900,4800)*soundstage.envelope(n,.04,.25 if kind=='brush-rustle' else .48)
    else:
        freqs=(920,1370) if kind in ('coin','polish') else (146.83,155.56,220)
        x=.017*soundstage.envelope(n,.01,.12 if kind!='sting' else .38)*sum(np.sin(2*np.pi*f*t) for f in freqs)/len(freqs)
    x[-min(n,240):]*=np.linspace(1,0,min(n,240),dtype=np.float32)
    return x.astype(np.float32)

def episode_overlay(im,sc,t):
    """Hindi text hook (first 3 seconds) and final cliffhanger/CTA; voice stays untouched."""
    a=shot(sc)
    if not ((a=='hook' and t<3.0) or (a=='payal' and t>=max(0,sc['duration']-4.1))):return im
    w,h=im.size
    scale=w/720
    fontpath='/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf'
    font=ImageFont.truetype(fontpath,max(14,round(39*scale)))
    small=ImageFont.truetype(fontpath,max(12,round(30*scale)))
    overlay=Image.new('RGBA',im.size,(0,0,0,0));dr=ImageDraw.Draw(overlay)
    if a=='hook':
        y=round(h*.83);dr.rounded_rectangle((round(w*.08),y,round(w*.92),y+round(100*scale)),radius=round(15*scale),fill=(49,44,43,226))
        dr.text((w/2,y+round(48*scale)),'दो बहनें, एक शरीर',font=font,fill=(250,234,202),anchor='mm')
    else:
        y=round(h*.775);dr.rounded_rectangle((round(w*.055),y,round(w*.945),y+round(147*scale)),radius=round(15*scale),fill=(44,43,54,236))
        dr.text((w/2,y+round(43*scale)),'क्या प्रिया अपना सपना छोड़ेगी?',font=small,fill=(250,235,213),anchor='mm')
        dr.text((w/2,y+round(101*scale)),'कमेंट में लिखें: भाग 2',font=font,fill=(248,210,134),anchor='mm')
    im.paste(overlay,(0,0),overlay)
    return im
def render_frame(sc,cfg,d,t,center,bg,grain,timeline,track):
    im,states,hands,mode,err=ORIGINAL_FRAME(sc,cfg,d,t,center,bg,grain,timeline,track)
    return episode_overlay(im,sc,t),states,hands,mode,err
