"""Blender 4/5 hybrid anime: hand-illustrated planar character rigs + true 3D sets."""
import bpy, math, sys, argparse, json
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from plan import validate
from art import mat,set_world,compact_rig,group,poly
from rig import build,pose,visible
from math import sin,cos,pi
a=argparse.ArgumentParser();a.add_argument("--plan",required=True);a.add_argument("--out",required=True);a.add_argument("--width",type=int,default=540);a.add_argument("--fps",type=int,default=30);a.add_argument("--landscape",action="store_true");a.add_argument("--still",type=int);args=a.parse_args(sys.argv[sys.argv.index("--")+1:])
if not(160<=args.width<=1080 and args.width%2==0 and 8<=args.fps<=30):a.error("even width 160–1080 and FPS 8–30")
p=validate(json.loads(Path(args.plan).read_text()));out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=True)
def contact_shadow(name):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata([(cos(i*pi/24)*.47,sin(i*pi/24)*.20,.019) for i in range(48)],[],[list(range(48))]);mesh.update()
    o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);o.data.materials.append(mat("363B4D"));return o
def setup(place):
    bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
    # remove orphan mesh data to bound memory when a long story changes sets
    for m in list(bpy.data.meshes):
        if not m.users:bpy.data.meshes.remove(m)
    scene=bpy.context.scene;scene.render.engine="BLENDER_WORKBENCH";sh=scene.display.shading
    sh.light="FLAT";sh.color_type="MATERIAL";sh.show_shadows=True;sh.show_cavity=False;sh.show_object_outline=False;sh.background_type="WORLD"
    scene.world.color=(.15,.20,.25);scene.view_settings.view_transform="Standard"
    set_world(place);hero=build("Ari");partner=build("Mira");compact_rig(hero["root"]);compact_rig(partner["root"]);shadows=[contact_shadow("hero shadow"),contact_shadow("partner shadow")]
    bpy.ops.object.camera_add(location=(0,-13,3.0));cam=bpy.context.object;scene.camera=cam;cam.data.type="ORTHO"
    scene.render.resolution_x=args.width if not args.landscape else int(round(args.width*16/9/2))*2
    scene.render.resolution_y=int(round(args.width*16/9/2))*2 if not args.landscape else args.width
    scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG";scene.render.fps=args.fps
    fx=group("impact flash")
    for j in range(8):
        ang=j*pi/4
        poly("spark",[(.065*cos(ang-.14),.065*sin(ang-.14)),(.27*cos(ang),.27*sin(ang)),(.065*cos(ang+.14),.065*sin(ang+.14))],-.22,"FFE5AA",fx)
    visible(fx,False)
    return scene,cam,hero,partner,shadows,fx
n=0;last=None
for idx,shot in enumerate(p["shots"]):
    if shot["place"]!=last:scene,cam,hero,partner,shadows,fx=setup(shot["place"]);last=shot["place"]
    frames=shot["seconds"]*args.fps
    for i in range(frames):
        n+=1
        if args.still is not None and n!=args.still:continue
        t=i/args.fps;u=i/max(1,frames-1)
        spacing={"wide":1.16,"medium":.98,"close":1.05}[shot["camera"]]
        c1=pose(hero,shot["hero"],shot.get("hero_emotion"),t,u,-1,spacing,shot["seconds"])
        c2=pose(partner,shot["partner"],shot.get("partner_emotion"),t,u,1,spacing,shot["seconds"])
        # Non-overlapping body centers. Limb contact remains choreography-specific.
        if partner["root"].location.x-hero["root"].location.x<.85:
            mid=(partner["root"].location.x+hero["root"].location.x)/2
            hero["root"].location.x=mid-.425;partner["root"].location.x=mid+.425
        for r,c,s in zip((hero,partner),(c1,c2),shadows):
            s.location.x=r["root"].location.x;s.scale.x=1+.17*c["lift"];s.scale.y=1+.12*c["lift"]
        bpy.context.view_layer.update()
        flash=False
        if shot["hero"]=="strike" and .48<=u<=.67:
            w=hero["arm1"][2].matrix_world.translation;h=partner["head"].matrix_world.translation
            if (w-h).length<.74:fx.location=(w.x,-.35,w.z);flash=True
        visible(fx,flash)
        style=shot["camera"];focus=partner if shot["partner"] in ("sad","dodge") else hero
        if style=="close":
            x=focus["root"].location.x;target=Vector((x,0,2.16+.28*focus["root"].location.z));scale=2.70-.15*u
        else:
            xs=[(obj.matrix_world @ Vector(v)).x for r in (hero,partner) for obj in r["root"].children_recursive if obj.type=="MESH" and not obj.hide_render for v in obj.bound_box]
            x=(min(xs)+max(xs))*.5
            target=Vector((x,0,1.57+.12*max(c1["lift"],c2["lift"])));scale=(7.15 if style=="wide" else 6.15)-.16*u
        if args.landscape:scale*=1.15
        elif style!="close":scale=max(scale,(max(xs)-min(xs)+.50)*16/9)
        if flash:target.x+=.026*sin(i*4.5)
        cam.location=(target.x+.12*sin(pi*u),-13,target.z+.75)
        cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.ortho_scale=scale
        scene.render.filepath=str(out/f"{n:05d}.png");bpy.ops.render.render(write_still=True)
        if args.still is not None:break
    if args.still is not None and n==args.still:break
print("ANIME_RENDER_COMPLETE",n)
