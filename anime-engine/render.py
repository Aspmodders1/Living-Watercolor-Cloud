"""Original planar anime-inspired character rigs in real 3D sets. Blender 4.x."""
import bpy, math, sys, argparse, json, random
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from plan import validate
from math import sin,cos,pi
a=argparse.ArgumentParser();a.add_argument("--plan",required=True);a.add_argument("--out",required=True);a.add_argument("--width",type=int,default=540);a.add_argument("--fps",type=int,default=30);a.add_argument("--landscape",action="store_true");a.add_argument("--still",type=int);args=a.parse_args(sys.argv[sys.argv.index("--")+1:])
assert 160<=args.width<=1080 and args.width%2==0 and 8<=args.fps<=30
p=validate(json.loads(Path(args.plan).read_text())); out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=True)
C={}
def mat(name,col):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name);m.diffuse_color=(*col,1);return m
def cube(name,loc,scale,col,bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(col)
    if bevel:
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);m=o.modifiers.new("Soft edges","BEVEL");m.width=bevel;m.segments=2
    return o
def poly(name,pts,y,m,parent=None):
    me=bpy.data.meshes.new(name);me.from_pydata([(x,y,z) for x,z in pts],[],[list(range(len(pts)))]);me.update();o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);o.data.materials.append(m);o.parent=parent;return o
def oval(name,x,z,rx,rz,y,m,parent):
    return poly(name,[(x+rx*cos(i*pi/20),z+rz*sin(i*pi/20)) for i in range(40)],y,m,parent)
def empty(name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;return o
def person(name,coat,hair,skin):
    dark=mat("ink",(.045,.051,.083));white=mat("eye white",(.98,.97,.88));iris=mat(name+" iris",(.09,.25,.35));root=empty(name)
    # planar shapes, layered along depth; joint anchors are real transform pivots
    parts={}
    for side in (-1,1):
        leg=empty(name+"Leg",root,(side*.17,0,1.06));parts["leg"+str(side)]=leg
        poly("pants",[(-.135,0),(.135,0),(.105,-.77),(-.10,-.77)],.015,dark,leg)
        oval("boot",side*.045,-.83,.17,.10,-.015,coat,leg)
        arm=empty(name+"Arm",root,(side*.30,-.035,1.68));parts["arm"+str(side)]=arm
        poly("sleeve",[(-.12,.04),(.12,.04),(.1,-.50),(-.095,-.50)],0,coat,arm)
        oval("hand",0,-.53,.105,.12,-.02,skin,arm)
    poly("coat border",[(-.35,1.77),(.35,1.77),(.25,1.10),(.32,.94),(-.32,.94),(-.25,1.10)],-.05,dark,root)
    poly("coat",[(-.31,1.74),(.31,1.74),(.21,1.10),(.28,.98),(-.28,.98),(-.21,1.10)],-.07,coat,root)
    poly("lapel",[(-.17,1.73),(.05,1.40),(.20,1.72),(.02,1.78)],-.09,white,root)
    head=empty(name+"Head",root,(0,-.09,1.99));parts["head"]=head
    oval("hair silhouette",0,.14,.36,.44,0,hair,head)
    poly("face",[(-.29,.25),(.29,.25),(.27,-.06),(.13,-.23),(0,-.27),(-.13,-.23),(-.27,-.06)],-.02,skin,head)
    poly("fringe",[(-.34,.26),(-.28,.46),(.10,.52),(.34,.32),(.28,.04),(.12,.30),(.02,.04),(-.07,.27),(-.23,.08)],-.045,hair,head)
    for side in (-1,1):
        eye=empty("eye",head,(side*.13,-.065,.025));parts["eye"+str(side)]=eye
        oval("eye ink",0,0,.087,.051,0,dark,eye);oval("eye white",0,-.004,.073,.035,-.009,white,eye);oval("iris",0,-.003,.035,.035,-.02,iris,eye);oval("glint",-.011,.012,.011,.012,-.025,white,eye)
        brow=poly("brow",[(-.075,.10),(.073,.10),(.062,.115),(-.07,.12)],-.078,dark,head);parts["brow"+str(side)]=brow
    mouth=oval("mouth",0,-.153,.052,.012,-.074,dark,head);parts["mouth"]=mouth
    return root,parts
def setup(shot,idx):
    bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene;scene.render.engine="BLENDER_WORKBENCH";sh=scene.display.shading;sh.light="STUDIO";sh.color_type="MATERIAL";sh.show_shadows=True;sh.show_cavity=True;sh.cavity_type="BOTH";sh.show_object_outline=False;sh.background_type="WORLD";scene.world.color=(.19,.30,.38);scene.view_settings.view_transform="Standard"
    ground=mat("ground"+shot["place"],{"forest":(.25,.39,.37),"ruins":(.31,.31,.42),"rooftop":(.32,.38,.48)}[shot["place"]])
    cube("Stage",(0,2,-.17),(40,36,.3),ground)
    rng=random.Random({"forest":163,"ruins":381,"rooftop":627}[shot["place"]]);mount=mat("distant",(.30,.43,.53));leaf=mat("canopy",(.16,.39,.39));bark=mat("trunk",(.24,.16,.17));stone=mat("stone",(.50,.48,.55))
    for i in range(16):
        x=rng.uniform(-11,11);y=rng.uniform(3,15);h=rng.uniform(2,6)
        if shot["place"]=="forest":
            cube("trunk",(x,y,h/2),(.30,.35,h),bark,.08)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=1,location=(x,y,h));o=bpy.context.object;o.scale=(1.3,1.1,1.5);o.data.materials.append(leaf)
        else: cube("architecture",(x,y,h/2),(rng.uniform(.7,1.8),1.1,h),stone if i%3 else mount,.07)
    for i in range(16):
        x=rng.uniform(-7,7);y=rng.uniform(1,6);cube("path stone",(x,y,.015),(.53,.31,.05),stone,.035)
    hero=person("Ari",mat("Ari coat",(.15,.49,.70)),mat("Ari hair",(.08,.09,.17)),mat("skin",(.98,.72,.55)))
    partner=person("Mira",mat("Mira coat",(.85,.37,.34)),mat("Mira hair",(.24,.13,.24)),mat("skin2",(.90,.65,.49)))
    # Ground contact shadows remain actual 3D contact cues.
    bpy.ops.object.camera_add(location=(0,-10,3.0));cam=bpy.context.object;scene.camera=cam;cam.data.type="ORTHO";cam.data.ortho_scale={"wide":6.4,"medium":6.0,"close":4.8}[shot["camera"]]
    scene.render.resolution_x=args.width if not args.landscape else int(round(args.width*16/9/2))*2
    scene.render.resolution_y=int(round(args.width*16/9/2))*2 if not args.landscape else args.width
    scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG";scene.render.fps=args.fps
    return scene,cam,hero,partner
def pose(rig,action,t,u,side,spacing):
    root,b=rig;dir=-side
    walk=action in ("walk","dash","dodge");freq=2.3 if action=="dash" else 1.3;cycle=sin(2*pi*freq*t)
    move=(.58*u if action=="walk" else .80*sin(pi*u) if action=="dash" else -.15*sin(pi*u) if action=="dodge" else .17*sin(pi*u) if action in ("reach","comfort","strike") else 0)
    root.location=(side*spacing+dir*move,0,.035*abs(cycle) if walk else .012*sin(2*pi*.7*t));root.rotation_euler.y=dir*(-.16 if action=="dash" else -.06 if action=="sad" else 0)
    for s in (-1,1):
        arm=b["arm"+str(s)];leg=b["leg"+str(s)];arm.rotation_euler.y=s*.12+(s*.52*cycle if walk else 0);leg.rotation_euler.y=-s*.43*cycle if walk else 0
    active=b["arm"+str(dir)]
    if action in ("reach","comfort","strike","guard"):
        angle={"reach":.95,"comfort":.76,"strike":1.8,"guard":.70}[action];active.rotation_euler.y=-dir*angle*(.25+.75*sin(pi*u))
    if action=="sad":b["head"].rotation_euler.y=side*.13
    else:b["head"].rotation_euler.y=dir*.07*sin(pi*u)
    blink=1-.92*max(0,1-abs((t+.35)%2.8-1.9)/.09)
    for s in (-1,1):b["eye"+str(s)].scale.z=blink
    b["mouth"].scale.z=2.1 if action in ("strike","dodge") else .85
n=0
for idx,shot in enumerate(p["shots"]):
    scene,cam,hero,partner=setup(shot,idx);frames=shot["seconds"]*args.fps
    for i in range(frames):
        n+=1
        if args.still is not None and n!=args.still:continue
        t=i/args.fps;u=i/max(1,frames-1)
        spacing={"wide":1.10,"medium":.90,"close":.69}[shot["camera"]]
        pose(hero,shot["hero"],t,u,-1,spacing);pose(partner,shot["partner"],t,u,1,spacing)
        cam.location=(.045*sin(pi*u),-10,2.8+.12*cos(pi*u));target=Vector((0,0,1.60 if shot["camera"]!="close" else 1.75));cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.ortho_scale-=.0006
        scene.render.filepath=str(out/f"{n:05d}.png");bpy.ops.render.render(write_still=True)
        if args.still is not None:break
    if args.still is not None and n==args.still:break
print("ANIME_RENDER_COMPLETE",n)
