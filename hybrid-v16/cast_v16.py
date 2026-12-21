"""Scene-aware painted cast: alpha-correct body silhouettes and real painted speech."""
from pathlib import Path
import sys, math, json
import numpy as np
from PIL import Image,ImageOps,ImageFilter
from scipy.ndimage import map_coordinates,gaussian_filter
ROOT=Path(__file__).resolve().parent; REPO=ROOT.parent
for d in ('hybrid-v13','hybrid-v12','hybrid-v15'):sys.path.insert(0,str(REPO/d))
import story_cast as old
from story_cast import W,H,CAT,SHAPES,NARRATOR
from unpack_assets import unpack
unpack()
CATFACE=json.loads((ROOT/'assets/faces/catalog.json').read_text())
YY,XX=np.mgrid[:84,:112].astype(np.float32)
RAD=np.sqrt(((XX-56)/52)**2+((YY-40)/40)**2)
FEATHER=np.clip((1-RAD)/.43,0,1);FEATHER=FEATHER**2*(3-2*FEATHER)
def smooth(x):x=np.clip(x,0,1);return x*x*(3-2*x)
def axis_warp(grid,c,src,dst,limit):
    # Continuous inverse piecewise-linear mapping of actual lip boundaries
    # with fixed outer face, no extra drawn ellipse or teeth.
    return np.interp(grid,[0,c-dst/2,c+dst/2,limit],[0,c-src/2,c+src/2,limit])
def warped(patch,src,dst):
    wx=axis_warp(XX,56,src[0],dst[0],111)
    wy=axis_warp(YY,38,src[1],dst[1],83)
    sx=XX+(wx-XX)*FEATHER;sy=YY+(wy-YY)*FEATHER
    return np.stack([map_coordinates(patch[:,:,i],[sy,sx],order=1,mode='nearest') for i in range(3)],axis=-1)
class Face:
    def __init__(self,k):
        p=ROOT/'assets/faces';self.info=CATFACE[k];self.base=Image.open(p/f'{k}-base.webp').convert('RGBA')
        self.keys=[np.array(Image.open(p/f'{k}-{s}.webp').convert('RGB'),np.float32) for s in ('rest','aa','oo','ee')]
        self.ap=np.asarray(self.info['apertures'],np.float32)
        x,y=self.info['mouth'];self.box=(x-56,y-38,x+56,y+46)
        # Neutral face stays stable. Mask is limited to painted lower-face skin.
        self.mask=Image.fromarray(np.uint8(FEATHER*255),'L')
    def frame(self,shape):
        w,o,r,teeth,tongue,closure=shape
        op=o*(1-closure)
        if op<.20:return self.base.copy()
        # Continuously derive the appropriate mouth geometry from Hindi phones.
        # Open/rounded/teeth donors are not toggled as whole replacement heads.
        q=float(smooth(r));e=float(smooth(teeth)*(1-q));a=max(0.,1-q-e)
        weights=np.array([a,q,e],np.float32);weights/=weights.sum()
        target=(float(np.clip(self.ap[0,0]*w/8,12,47)),float(np.clip(op/8*self.ap[1,1],1.8,23)))
        # All contributing source lips share the same target landmarks before
        # texture blend; the outside of the lower face is stationary.
        m=np.zeros_like(self.keys[0])
        for i,weight in enumerate(weights,1):
            if weight>.001:m+=weight*warped(self.keys[i],self.ap[i],target)
        out=self.base.copy();patch=Image.fromarray(np.uint8(np.clip(m,0,255)),'RGB').convert('RGBA')
        basepatch=out.crop(self.box)
        # Keep the silhouette exactly from the neutral artwork, even in motion.
        patch.putalpha(basepatch.getchannel('A'))
        patch=Image.composite(patch,basepatch,self.mask)
        u=float(smooth(op/.95));out.paste(Image.blend(basepatch,patch,u),self.box[:2])
        return out
def scale(im,size):
    return im.convert('RGBa').resize(size,Image.Resampling.LANCZOS).convert('RGBA')
def lighting(im,bg,x,y):
    arr=np.asarray(im,dtype=np.float32).copy();a=arr[:,:,3]/255.
    # Model the same ambient colour as the nearby scene, without bleaching skin.
    sample=bg.crop((max(0,x),max(0,y),min(W,max(x+im.width,1)),min(H,max(y+im.height,1))))
    if sample.width and sample.height:
        light=np.asarray(sample.resize((1,1)),float)[0,0,:3];tint=np.clip((light-light.mean())*.12,-11,11)
        arr[:,:,:3]=arr[:,:,:3]*.95+tint
    # Edge light wrap uses only the first few translucent pixels, not
    # a white stroke; preserve fine watercolor hair detail.
    edge=np.clip(1-gaussian_filter(a,1.7),0,.17)*(a>0)
    if sample.width and sample.height:arr[:,:,:3]=arr[:,:,:3]*(1-edge[:,:,None])+light*edge[:,:,None]
    return Image.fromarray(np.uint8(np.clip(arr,0,255)),'RGBA')
def grade(bg,when):
    if when=='day':return bg.convert('RGB')
    s={'night':(.56,.66,.86),'evening':(.95,.80,.72),'morning':(1.025,1.015,.97)}[when]
    return Image.fromarray(np.uint8(np.clip(np.asarray(bg.convert('RGB'),np.float32)*s,0,255)),'RGB')
def breath(im,t):
    # Smooth anchored breathing sway; the bottom row (feet) never translates.
    w,h=im.size;step=24;mesh=[]
    for y0 in range(0,h,step):
        y1=min(h,y0+step)
        def dx(y):return 1.05*math.sin(t*2.1)*(1-y/h)**1.7
        def dy(y):return .7*math.sin(t*2.1+.5)*math.sin(math.pi*y/h)
        mesh.append(((0,y0,w,y1),(dx(y0),y0+dy(y0),dx(y1),y1+dy(y1),w+dx(y1),y1+dy(y1),w+dx(y0),y0+dy(y0))))
    return im.convert('RGBa').transform(im.size,Image.Transform.MESH,mesh,Image.Resampling.BICUBIC).convert('RGBA')
def camera(im,t):
    # One small continuous dolly, crop only; no discrete duplicate frames.
    z=1.006+.012*(1-math.exp(-max(0,t)*.4));w,h=round(W*z),round(H*z)
    return ImageOps.fit(im,(w,h),method=Image.Resampling.BICUBIC).crop(((w-W)//2,(h-H)//2,(w-W)//2+W,(h-H)//2+H))
class PaintedCast(old.PaintedCast):
    def __init__(self):
        super().__init__();self.actors.update({k:Image.open(ROOT/f'assets/cast/{k}.webp').convert('RGBA') for k in CATFACE})
        self.faces={k:Face(k) for k in CATFACE};self.previous=None;self.scene=None;self.original=None
    def original_face(self,shape):
        # Keep the previously approved painted V13 original face, not V15 doodle.
        if self.original is None:
            from render_v12 import Speech,ART
            self.original=Speech();self.art=ART
        a=np.asarray(shape);names=list(SHAPES);dist=[np.linalg.norm((np.array(SHAPES[n])-a)*[.6,1,3,2,1,3]) for n in names]
        order=np.argsort(dist)[:2];one,two=[self.art[names[i]] for i in order]
        d0,d1=[dist[i] for i in order]
        return Image.blend(self.original.keys[one],self.original.keys[two],float(d0/max(1e-5,d0+d1)))
    def portrait(self,design,bg,t,shape,emotion):
        if design=='original_hero':
            im=self.original_face(shape)
            # Approved original source portrait is a different native layout.
            im=ImageOps.fit(im,(420,560),method=Image.Resampling.LANCZOS)
            s=1.82;x=round(W/2-im.width*s/2);y=20
        else:
            f=self.faces[design];im=f.frame(shape)
            s=3.25;x=round(W/2-f.info['mouth'][0]*s);y=174
        # Move whole head and shoulders minimally, not a detached head over a body.
        im=im.convert('RGBa').rotate(.40*math.sin(t*2.25)+.16*math.sin(t*3.6)*shape[1]/8,Image.Resampling.BICUBIC,center=(im.width*.5,im.height*.8)).convert('RGBA')
        im=scale(im,(round(im.width*s),round(im.height*s)))
        y+=round(2*math.sin(t*1.7));bg=bg.filter(ImageFilter.GaussianBlur(13)).convert('RGBA')
        bg.alpha_composite(lighting(im,bg,x,y),(x,y))
        return bg.convert('RGB')
    def body(self,design,t,flip):
        im=breath(self.actors[design],t)
        return ImageOps.mirror(im) if flip else im
    def frame(self,scene,plan,t,active=None,shape=SHAPES['REST'],duration=None):
        if scene.get('action') in ('walk','cup'):
            # Explicit regression lock: the accepted V15 action code is unchanged.
            return super().frame(scene,plan,t,active,shape,duration)
        ids={k['id']:k for k in plan['cast']};bg=self.bg[scene['location']].copy().convert('RGBA');cs=scene['cast'];n=len(cs)
        if self.scene is not scene or t==0:
            self.scene=scene;self.previous=None
        if active and active['speaker']!=NARRATOR:self.previous=active['speaker']
        elif active and active['speaker']==NARRATOR:self.previous=None
        elif self.previous is None and scene.get('shot') in ('medium','close'):
            first=next(iter(scene.get('speech',[])),None)
            if first and first['speaker'] in cs:self.previous=first['speaker']
        if self.previous in cs:
            img=self.portrait(ids[self.previous]['design'],bg,t,shape,active.get('emotion','calm') if active else 'calm')
            return camera(grade(img,scene.get('time','day')),t)
        # Wide scene only: grounded transparent silhouettes with shadows aligned
        # to each actor. All speakers get dedicated painted portrait coverage.
        floor={'courtyard':830,'home':840,'village':848,'clinic':838,'school':840}[scene['location']]
        for i,k in enumerate(cs):
            d=ids[k]['design'];im=self.body(d,t+i*.11,n>1 and i==n-1)
            h=round((580 if n<3 else 510)*CAT[d]['height_m']/1.7);w=round(im.width*h/im.height)
            x=round(W*(i+1)/(n+1)-w/2);y=floor-h
            im=scale(im,(w,h))
            shadow=Image.new('RGBA',(W,H));sil=im.getchannel('A').resize((w,round(h*.16)),Image.Resampling.BILINEAR)
            sh=Image.new('RGBA',sil.size,(69,47,36,0));sh.putalpha(sil.point(lambda a:round(a*.22)))
            shadow.alpha_composite(sh,(x+20,floor-round(h*.075)));bg.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9)))
            contact=Image.new('RGBA',(W,H))
            from PIL import ImageDraw
            ImageDraw.Draw(contact).ellipse((x+w*.21,floor-5,x+w*.82,floor+6),fill=(54,37,26,118))
            bg.alpha_composite(contact.filter(ImageFilter.GaussianBlur(4)))
            bg.alpha_composite(lighting(im,bg,x,y),(x,y))
        return camera(grade(bg,scene.get('time','day')),t)
