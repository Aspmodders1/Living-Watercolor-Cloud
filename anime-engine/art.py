"""Hand-authored planar illustrations and low-poly cinematic 3D sets."""
import bpy,math,random
from math import sin,cos,pi
def color(value):
    rgb=[int(value[i:i+2],16)/255 for i in (0,2,4)]
    # sRGB palette -> linear material colors, Standard display transform.
    return tuple(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb)
def mat(hexcode):
    key="ink-"+hexcode
    m=bpy.data.materials.get(key) or bpy.data.materials.new(key);m.diffuse_color=(*color(hexcode),1);return m
def group(name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;return o
def poly(name,pts,y,col,parent=None):
    me=bpy.data.meshes.new(name);me.from_pydata([(x,y,z) for x,z in pts],[],[list(range(len(pts)))]);me.update();o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);o.data.materials.append(mat(col));o.parent=parent;return o
def oval(name,x,z,rx,rz,y,col,parent=None):
    return poly(name,[(x+rx*cos(i*pi/20),z+rz*sin(i*pi/20)) for i in range(40)],y,col,parent)
def line(name,pts,width,y,col,parent=None):
    # rounded caps and segments; suitable for hand-drawn details
    for i,(a,b) in enumerate(zip(pts,pts[1:])):
        dx=b[0]-a[0];dz=b[1]-a[1];n=math.hypot(dx,dz) or 1;nx=-dz/n*width/2;nz=dx/n*width/2
        poly(name+str(i),[(a[0]+nx,a[1]+nz),(b[0]+nx,b[1]+nz),(b[0]-nx,b[1]-nz),(a[0]-nx,a[1]-nz)],y,col,parent)
        oval(name+"cap"+str(i),a[0],a[1],width/2,width/2,y,col,parent)
def shape(name,pts,y,fill,parent,outline="19222E",thickness=.018):
    p=poly(name,pts,y,fill,parent)
    line(name+" ink",pts+[pts[0]],thickness,y-.002,outline,parent);return p
def cube(name,loc,scale,col,bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(mat(col))
    if bevel:
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);m=o.modifiers.new("beveled","BEVEL");m.width=bevel;m.segments=1
    return o
def ico(name,loc,scale,col):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1,location=loc);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(mat(col));return o
def cylinder(name,loc,radius,depth,col,vertices=9):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=radius,depth=depth,location=loc);o=bpy.context.object;o.name=name;o.data.materials.append(mat(col));return o
def set_world(place):
    palette={"forest":("4B5669","758D91","A9C5B1","52786C","344B55","987B6F"),"ruins":("45445C","8B91AD","D4A58F","73718A","4D526D","A99796"),"rooftop":("474F68","899DB4","E7BA9B","65798C","455267","A2A4AD")}[place]
    ground,haze,sky,mid,near,light=palette
    cube("floor",(0,3,-.11),(40,38,.2),ground)
    cube("foreground floor face",(0,-11.9,-2.5),(45,.10,5),ground)
    # large painted sky plane behind real 3D geometry
    poly("sky",[(-50,-5),(50,-5),(50,30),(-50,30)],34,sky)
    oval("sun",2.1,4.6,.74,.74,32,"F7DCA9")
    for j in range(4):
        z=3+j*.14;poly("cloud strip",[(-10,z),(-5,z+.40),(0,z+.16),(7,z+.22),(12,z-.16)],30-j*.1,["B7C8C0","B8C5C2","C7CDD0","D4D5CA"][j])
    rng=random.Random({"forest":91,"ruins":52,"rooftop":38}[place])
    if place=="forest":
        for band,(depth,base,leaves) in enumerate([(20,haze,"86A99D"),(10,mid,"638F7C"),(5,near,"426B60")]):
            for j in range(11):
                x=-11+j*2.2+rng.uniform(-.6,.6);h=rng.uniform(3.5,6.5);r=rng.uniform(.18,.34)
                cylinder("cedar trunk",(x,depth,h/2),r,h,base)
                for i in range(3):ico("tree crown",(x+rng.uniform(-.35,.35),depth+.1,h-.4+i*.42),(1.35-i*.17,.75,1.1),leaves)
        for i in range(26):
            x=rng.uniform(-6,6);y=rng.uniform(1.8,6);ico("moss rock",(x,y,.09),(rng.uniform(.14,.43),.2,.15),["627E71","61716E","8A9180"][i%3])
        for s in (-1,1):
            for i in range(5):
                x=s*(2.65+i*.32);y=.6+i*.62;ico("fern", (x,y,.18),( .38,.3,.28),"395C52")
    else:
        for i in range(16):
            x=-13+i*1.8;h=rng.uniform(2.5,7);y=20 if place=="rooftop" else 13
            cube("distant towers",(x,y,h/2),(rng.uniform(.8,1.6),1.4,h),haze)
        for i in range(8):
            x=-7+i*2.;h=rng.uniform(2.3,4.2);y=6.4
            cube("stone plinth",(x,y,.25),(.82,.9,.5),near,.04)
            cube("pier",(x,y,h/2+.25),(.55,.72,h),mid,.06)
            cube("capital",(x,y,h+.34),(.85,.92,.22),light,.03)
            for z in (.7,1.25,1.8,2.35):
                if z<h:cube("stone seam",(x,y-.368,z),(.55,.014,.024),near)
        cube("parapet",(0,4.2,.35),(18,.46,.70),near,.04)
        cube("parapet cap",(0,4.2,.74),(18,.62,.12),light,.04)
    for i in range(20):
        x=(i%5-2)*.86;y=(i//5)*.82-.15
        cube("courtyard slabs",(x,y,.004),(.81,.77,.016),["737D85","78858B","657781","82918F"][i%4],.015)
    # independent shadow geometry placed at the foot of actors by renderer.

def compact_rig(root):
    """Bake static illustration pieces per transform group; keep every movable joint."""
    parents=[root,*[x for x in root.children_recursive if x.type=="EMPTY"]]
    for parent in parents:
        meshes=[x for x in parent.children if x.type=="MESH"]
        if len(meshes)<2:continue
        verts=[];faces=[];mats=[];indices=[]
        for o in meshes:
            offset=len(verts);mx=o.matrix_basis
            verts.extend(tuple(mx @ v.co) for v in o.data.vertices)
            for f in o.data.polygons:
                faces.append(tuple(offset+i for i in f.vertices))
                m=o.data.materials[f.material_index]
                if m not in mats:mats.append(m)
                indices.append(mats.index(m))
        mesh=bpy.data.meshes.new(parent.name+" illustration");mesh.from_pydata(verts,[],faces);mesh.update()
        for m in mats:mesh.materials.append(m)
        for f,i in zip(mesh.polygons,indices):f.material_index=i
        merged=bpy.data.objects.new(parent.name+" art",mesh);bpy.context.collection.objects.link(merged);merged.parent=parent
        for o in meshes:
            old=o.data;bpy.data.objects.remove(o,do_unlink=True)
            if old.users==0:bpy.data.meshes.remove(old)
