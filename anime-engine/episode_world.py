"""Original Blender 3D cinematic sets for the Lost Lantern episode."""
import bpy,random,math
from art import cube,ico,cylinder,poly,oval,mat
def world(stage):
    # real 3D ground / terrain; flat cel colors, layered atmospheric distance
    themes=[("344353","56717A","9AAAB0","294A53","193742","8B9BA3"),("354452","536B7A","98A9AB","2C4B55","213745","81949D"),("344454","506873","7E939C","30505A","203645","8FA0A6"),("243442","415562","6D7F8E","254551","152D3C","72848E"),("233C49","436978","7B9B9D","2D5760","163845","9AB9B1"),("514B57","806C79","E0AE98","5C666D","373A4A","E6C19B")]
    floor,far,sky,mid,near,light=themes[stage]
    cube("ground",(0,3,-.10),(45,40,.20),floor);cube("foreground face",(0,-11.9,-2.5),(48,.10,5),floor)
    poly("sky plane",[(-70,-10),(70,-10),(70,36),(-70,36)],34,sky)
    # distant soft horizon bands, actual geometry in 3D space
    for j in range(4):
        z=1.2+j*.75;poly("mist ridge",[(-25,z-.8),(-15,z+.4),(-9,z+.2),(-4,z+1.0),(0,z+.2),(5,z+.75),(12,z+.35),(18,z+.9),(25,z-.4),(25,-4),(-25,-4)],30-j*.4,[far,"536A74","465C67","405561"][j])
    if stage!=5:
        oval("moon",2.15,5.5,.48,.48,31,"C4D6D0")
    else:oval("sun",2.9,4.7,.78,.78,31,"F7D5AE")
    rng=random.Random(912+stage)
    for band,(depth,col,crown) in enumerate([(18,far,"597C83"),(10,mid,"436D70"),(5,near,"2A5058")]):
        for j in range(10):
            x=-11+j*2.45+rng.uniform(-.8,.8);h=rng.uniform(3.0,6.8);rad=rng.uniform(.13,.25)
            if stage==5 and band==2 and abs(x)<4:continue
            cylinder("tree trunk",(x,depth,h/2),rad,h,col,8)
            for k in range(2):
                o=cylinder("branch",(x+(-1)**k*.24,depth,h*.67+k*.45),rad*.48,1.30,col,7);o.rotation_euler.y=(-1)**k*.43
            for k in range(3):ico("canopy",(x+rng.uniform(-.3,.3),depth+.1,h-.55+k*.43),(1.05-k*.13,.75,1.07),crown)
    for j in range(18):
        x=rng.uniform(-6,6);y=rng.uniform(1.4,5.4)
        if stage==5 and abs(x)<3:continue
        ico("rocks",(x,y,.10),(rng.uniform(.15,.42),.23,.15),mid if j%2 else near)
    # walking path with staggered stones
    for j in range(15):
        x=(j%5-2)*.87;y=(j//5)*.72-.15
        cube("path paver",(x,y,.008),(.79,.65,.025),["697B82","586D75","75848D"][j%3],.025)
    if stage==2:
        cube("river",(0,3,.025),(26,6,.03),"275863")
        for j in range(23):
            x=rng.uniform(-8,8);y=rng.uniform(1.7,5.2)
            cube("water highlight",(x,y,.051),(.65+rng.random(),.025,.004),"6A9498")
        for j in range(15):
            x=-5.6+j*.8;cube("wooden bridge board",(x,0,.047),(.76,2.8,.09),"716768" if j%3 else "8C7D71",.03)
        for j in range(9):
            x=-5.6+j*1.4;cube("bridge post",(x,1.33,.5),(.15,.15,1.0),"494650",.025)
        cube("bridge railing",(0,1.33,.96),(12,.15,.16),"6B6062",.02)
    if stage==5:
        for x,y,s in [(-2.65,5.0,1.0),(1.8,4.5,1.18),(4.5,7,.86),(-5,7,.72)]:
            cube("home walls",(x,y,.83*s),(1.65*s,1.35*s,1.65*s),"8F766F",.03)
            for sign in (-1,1):
                roof=cube("roof",(x+sign*.43*s,y,1.84*s),(1.12*s,1.64*s,.16*s),"554A5A",.025);roof.rotation_euler.y=sign*.48
            cube("front doorway",(x,y-.69*s,.49*s),(.45*s,.035,.94*s),"423D4D")
            for dx in (-.52,.52):
                cube("warm window",(x+dx*s,y-.70*s,1.10*s),(.32*s,.045,.37*s),"F1C482",.015)
                cube("window mullion",(x+dx*s,y-.73*s,1.10*s),(.025*s,.018,.37*s),"866C65")
            cube("threshold",(x,y-.73*s,.07*s),(.74*s,.38*s,.13*s),"B69186",.02)
    for s in (-1,1):
        for j in range(5):
            x=s*(2.7+j*.38);y=.3+j*.55
            ico("foreground shrubs",(x,y,.17),(.43,.27,.25),near)
