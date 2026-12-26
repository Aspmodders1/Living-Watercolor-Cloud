"""Reusable original anime cutout cast. Segmented IK limbs, secondary animation, facial acting."""
from math import sin,cos,pi
from art import group,shape,poly,oval,line
from motion import choreography,ik,angle,EMOTION,clamp,smooth
INK="1E2635";WHITE="FFF1DD"
PALETTES={
    "Ari":{"hair":"263645","hairlight":"506878","hairshadow":"17252C","skin":"F5C49D","shadow":"D99075","blush":"E8A18B","coat":"296D86","coatshadow":"19485B","trim":"80B8BD","pants":"303C50","eye":"317A88","scarf":"D8B267"},
    "Mira":{"hair":"543C57","hairlight":"956A80","hairshadow":"392A46","skin":"F4C7AD","shadow":"D79889","blush":"E9A6A3","coat":"B95D6C","coatshadow":"783D58","trim":"F2AB9C","pants":"42384E","eye":"8B597B","scarf":"E0C494"}}
def segment(parent,name,length,w0,w1,base,shadow,trim=None):
    q=group(name,parent)
    shape(name,[(-w0, .035),(w0,.035),(w1,-length),(-w1,-length)],0,base,q,thickness=.012)
    poly("cell shadow",[(w0*.18,.024),(w0*.87,.024),(w1*.86,-length+.005),(w1*.10,-length+.005)],-.006,shadow,q)
    if trim:
        poly("trim",[(-w1,-length+.075),(w1,-length+.075),(w1,-length+.018),(-w1,-length+.018)],-.010,trim,q)
    return q
def face(parent,p,name):
    head=group(name+" head",parent,(0,-.15,2.37));f={}
    # rear hair and side locks; silhouettes and broad cel highlights
    hairback=[(-.38,.26),(-.34,.49),(-.16,.58),(.12,.60),(.33,.46),(.41,.25),(.36,-.25),(.23,-.53 if name=="Mira" else -.22),(.05,-.34),(-.22,-.39),(-.40,-.22)]
    shape("hair back",hairback,.035,p["hairshadow"],head,thickness=.014)
    lock=group("back lock",head,(.25,.024,.19));shape("long hair" if name=="Mira" else "side tuft",[(0,.12),(.13,.04),(.10,-.55 if name=="Mira" else -.29),(-.09,-.36),(-.06,-.14)],0,p["hair"],lock,thickness=.012);f["lock"]=lock
    # ears, jaw, tapered chin, shaded cheek
    for s in (-1,1):
        oval("ear",s*.31,-.015,.068,.11,-.007,p["shadow"],head);oval("inner ear",s*.34,-.02,.03,.06,-.012,p["skin"],head)
    shape("face",[(-.305,.25),(-.29,.38),(-.13,.44),(.13,.42),(.29,.28),(.31,.03),(.262,-.14),(.13,-.255),(0,-.30),(-.135,-.255),(-.27,-.14),(-.31,.03)],-.025,p["skin"],head,thickness=.012)
    poly("face cel shadow",[(.14,.41),(.29,.28),(.30,.02),(.252,-.13),(.12,-.24),(0,-.28),(.085,-.19),(.155,-.10),(.22,.18)],-.030,p["shadow"],head)
    # brows and eyes are independent groups for natural blink, gaze and expressions
    for s in (-1,1):
        eye=group("eye"+str(s),head,(s*.145,-.049,.078));f["eye"+str(s)]=eye
        poly("eye liner",[(-.114,.008),(-.072,.058),(.02,.073),(.108,.045),(.119,-.006),(.064,-.049),(-.058,-.048)],0,INK,eye)
        poly("sclera",[(-.098,.005),(-.062,.038),(.025,.05),(.096,.031),(.103,-.010),(.059,-.04),(-.055,-.037)],-.003,WHITE,eye)
        iris=group("iris",eye,(0,-.007,0));f["iris"+str(s)]=iris
        oval("iris edge",0,.008,.048,.052,0,INK,iris);oval("iris",0,.004,.037,.042,-.003,p["eye"],iris)
        oval("pupil",0,.008,.019,.032,-.006,INK,iris);oval("large catchlight",-.018,.025,.015,.012,-.009,"FFF9E8",iris);oval("small catchlight",.017,-.015,.007,.006,-.010,"FFF9E8",iris)
        line("upper lash",[(-.115,.006),(-.074,.058),(.015,.071),(.106,.042)],.014,-.016,INK,eye)
        brow=group("brow"+str(s),head,(s*.145,-.072,.184));f["brow"+str(s)]=brow
        poly("brow",[(-.104,.005),(-.040,.027),(.10,.012),(.092,-.006),(-.032,.007)],0,p["hairshadow"],brow)
        oval("cheek",s*.18,-.082,.067,.022,-.053,p["blush"],head)
        tear=group("tear",head,(s*.18,-.075,-.032));oval("water",0,-.017,.019,.041,0,"A8E2EF",tear);oval("glint",-.004,.004,.006,.011,-.003,"F6FFFF",tear);f["tear"+str(s)]=tear
    line("nose",[(-.016,.025),(.014,-.065),(.042,-.069)],.011,-.058,p["shadow"],head)
    line("nose light",[(-.021,-.055),(-.013,-.076)],.008,-.06,"FCE0C0",head)
    # mouth variants cross-fade by scale and are never concurrently visible
    mouths={}
    for variant in ("neutral","sad","smile","open","grit"):
        gr=group("mouth "+variant,head,(0,-.08,-.167));mouths[variant]=gr
        if variant=="neutral":line("lips",[(-.052,0),(0,-.009),(.055,.002)],.014,0,INK,gr)
        elif variant=="sad":line("frown",[(-.063,-.008),(0,.011),(.063,-.008)],.015,0,INK,gr)
        elif variant=="smile":line("smile",[(-.075,.015),(-.036,-.013),(.024,-.018),(.076,.014)],.018,0,INK,gr)
        elif variant=="open":oval("mouth",0,-.008,.065,.043,0,INK,gr);oval("tongue",0,-.026,.041,.012,-.003,"C96D77",gr)
        else: shape("teeth",[(-.058,.022),(.064,.018),(.051,-.031),(-.05,-.029)],0,WHITE,gr,thickness=.012)
    f["mouths"]=mouths
    # front locks, distinctive silhouette, geometric highlights
    if name=="Ari":
        fringe=[(-.37,.24),(-.33,.45),(-.16,.56),(-.02,.53),(.07,.61),(.19,.49),(.35,.49),(.37,.20),(.29,.02),(.19,.31),(.10,.13),(.03,.34),(-.08,.12),(-.12,.33),(-.25,.09),(-.28,.30)]
        highlight=[(-.29,.43),(-.13,.51),(.01,.48),(-.05,.41),(-.22,.34)]
    else:
        fringe=[(-.38,.2),(-.33,.43),(-.17,.54),(.04,.57),(.26,.48),(.37,.31),(.31,.035),(.22,.22),(.07,.35),(-.027,.34),(-.16,.17),(-.28,.06),(-.26,.29)]
        highlight=[(-.28,.39),(-.12,.49),(.12,.49),(.27,.37),(.05,.40),(-.12,.37)]
    shape("fringe",fringe,-.092,p["hair"],head,thickness=.014);poly("hair reflection",highlight,-.097,p["hairlight"],head)
    line("hair strand",[(-.18,.47),(-.10,.43),(-.025,.35)],.009,-.099,p["hairshadow"],head);line("hair strand",[(.17,.46),(.25,.37),(.29,.25)],.010,-.099,p["hairshadow"],head)
    f["head"]=head
    return f
def build(name):
    p=PALETTES[name];root=group(name);body=group("body",root);r={"root":root,"body":body}
    # Lower body: rear and front depth layers, independent hip/knee/ankle geometry.
    for s in (-1,1):
        y=.035 if s==-1 else -.018
        leg1=segment(body,"upper leg",.59,.142,.105,p["pants"],"202B3D");leg1.location.y=y
        leg2=segment(body,"shin",.59,.11,.077,p["pants"],"202B3D");leg2.location.y=y
        foot=group("boot",root,(0,y-.025,0));shape("boot",[(-.091,.07),(.092,.07),(.19,-.025),(.19,-.10),(-.13,-.10),(-.13,-.035)],0,"273445",foot,thickness=.013)
        poly("boot toe",[(.00,-.023),(.17,-.035),(.17,-.078),(.00,-.078)],-.006,"536477",foot)
        line("sole",[(-.12,-.09),(.18,-.09)],.022,-.009,INK,foot);line("boot seam",[(-.04,.055),(.04,.005),(.14,-.012)],.012,-.010,p["trim"],foot)
        r["leg"+str(s)]=(leg1,leg2,foot,y)
    # torso and coat panels
    shape("coat",[(-.32,2.03),(-.18,2.16),(.18,2.16),(.34,2.02),(.26,1.66),(.24,1.42),(.34,1.23),(.19,1.16),(0,1.28),(-.20,1.16),(-.34,1.23),(-.24,1.45),(-.27,1.70)],-.055,p["coat"],body,thickness=.019)
    poly("jacket cel shadow",[(.15,2.12),(.30,2.01),(.23,1.67),(.21,1.44),(.30,1.23),(.19,1.19),(.015,1.33),(.11,1.57)],-.061,p["coatshadow"],body)
    shape("shirt placket",[(-.16,2.14),(.15,2.14),(.072,1.77),(-.058,1.78)],-.066,WHITE,body,thickness=.012)
    poly("neck",[(-.105,2.27),(.10,2.27),(.11,2.13),(0,2.075),(-.12,2.14)],-.083,p["skin"],body)
    shape("left collar",[(-.17,2.15),(-.25,2.04),(-.12,1.87),(0,1.99)],-.09,p["trim"],body,thickness=.012)
    shape("right collar",[(.16,2.15),(.25,2.04),(.11,1.88),(0,1.99)],-.091,p["trim"],body,thickness=.012)
    line("zip seam",[(0,1.89),(0,1.37)],.012,-.078,INK,body)
    for z in (1.76,1.58,1.41):oval("brass button",.035,z,.018,.018,-.08,p["scarf"],body)
    line("pocket",[(-.24,1.46),(-.12,1.50)],.016,-.078,p["trim"],body);line("pocket",[(.13,1.50),(.23,1.46)],.016,-.078,p["trim"],body)
    scarf=group("scarf tail",body,(-.07,.005,2.07));shape("scarf flutter",[(0,.01),(.12,.03),(.29,-.16),(.38,-.31),(.22,-.27),(.12,-.15)],0,p["scarf"],scarf,thickness=.015);r["scarf"]=scarf
    # arm pieces; shoulder/elbow/wrist solved each frame
    for s in (-1,1):
        y=-.102 if s==1 else -.075
        arm1=segment(body,"upper sleeve",.38,.107,.082,p["coat"],p["coatshadow"]);arm1.location.y=y
        arm2=segment(body,"lower sleeve",.35,.084,.060,p["coat"],p["coatshadow"],p["trim"]);arm2.location.y=y-.008
        hand=group("hand",body,(0,y-.021,0))
        shape("palm",[(-.058,0),(.041,.006),(.076,-.045),(.058,-.12),(.019,-.141),(-.008,-.13),(-.026,-.15),(-.059,-.13),(-.077,-.075)],0,p["skin"],hand,thickness=.009)
        line("finger",[(-.034,-.07),(-.029,-.124)],.007,-.008,p["shadow"],hand);line("finger",[(.001,-.068),(.008,-.126)],.007,-.008,p["shadow"],hand);line("thumb",[(.054,-.05),(.02,-.087)],.008,-.008,p["shadow"],hand)
        r["arm"+str(s)]=(arm1,arm2,hand,y)
    r.update(face(body,p,name));return r
def place_segment(o,a,b,y):
    o.location=(a[0],y,a[1]);o.rotation_euler.y=angle(a,b)
def visible(gr,on):
    for o in [gr,*gr.children_recursive]:o.hide_render=not on
def pose(r,action,emotion,t,u,side,spacing,duration):
    c=choreography(action,t,u,side,duration);d=-side;root=r["root"];body=r["body"]
    root.location=(side*spacing+c["move"],0,c["lift"]);body.location=(0,0,-c["crouch"]+c["breathing"]);body.rotation_euler.y=-c["lean"]
    # IK target conversion compensates for body tilt and vertical crouch:
    def unbody(v):
        x,z=v[0],v[1]-body.location.z;a=body.rotation_euler.y
        return (cos(a)*x-sin(a)*z,sin(a)*x+cos(a)*z)
    for s in (-1,1):
        up,lo,foot,y=r["leg"+str(s)];target=unbody(c["feet"][s]);hip=(s*.145,1.30);k,ankle=ik(hip,target,.59,.59,d)
        place_segment(up,hip,k,y);place_segment(lo,k,ankle,y)
        # Foot comes from actual solved ankle and remains on root plane
        a=body.rotation_euler.y;foot.location=(cos(a)*ankle[0]+sin(a)*ankle[1],y-.025,-sin(a)*ankle[0]+cos(a)*ankle[1]+body.location.z);foot.rotation_euler.y=0
        up,lo,hand,y=r["arm"+str(s)];shoulder=(s*.29,2.015);target=c["hands"][s];k,wrist=ik(shoulder,target,.38,.35,-s)
        place_segment(up,shoulder,k,y);place_segment(lo,k,wrist,y-.008);hand.location=(wrist[0],y-.021,wrist[1]);hand.rotation_euler.y=angle(k,wrist)
    emotion=emotion or EMOTION[action];v=smooth(u/.25)
    sad=emotion=="sad";happy=emotion in ("happy","warm","relieved");angry=emotion in ("angry","determined");shock=emotion=="surprised"
    r["head"].rotation_euler.y=(side*.10 if sad else -d*.05 if happy else d*.04 if angry else 0)*v+.015*sin(t*3)
    r["lock"].rotation_euler.y=.07*sin(t*5)+c["lean"]*.35;r["scarf"].rotation_euler.y=.12*sin(t*5+.4)+c["lean"]*.5
    blink=1-.93*max(0,1-abs((t+.48+(side+1)*.31)%2.7-1.6)/.10)
    for s in (-1,1):
        eye=r["eye"+str(s)];eye.scale.z=blink*(.70 if sad else .62 if angry else 1.12 if shock else .94 if happy else 1.0)
        brow=r["brow"+str(s)];brow.rotation_euler.y=s*((-.20 if sad else .31 if angry else -.10 if shock else 0)*v);brow.location.z=.184+(.036 if shock else -.028 if angry else .015 if sad else 0)*v
        iris=r["iris"+str(s)];iris.location.x=d*.018;iris.location.z=-.012 if sad else .002
        tear=r["tear"+str(s)];visible(tear,sad and u>.35);tear.location.z=-.032-.12*smooth((u-.35)/.65)
    form="grit" if angry and action in ("strike","dash") else "open" if shock else "sad" if sad else "smile" if happy else "neutral"
    for k,m in r["mouths"].items():visible(m,k==form)
    return c
