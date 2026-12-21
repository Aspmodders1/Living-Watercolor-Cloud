"""V17 replaces only the flawed close-up compositing path."""
from pathlib import Path
import sys,math
from PIL import Image,ImageOps,ImageFilter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'hybrid-v16'))
import cast_v16 as v16
from cast_v16 import REPO,W,H,CAT,SHAPES,old,scale,lighting,grade,camera
from unpack_v17 import unpack
unpack()
from face_v17 import WholeFace
class PaintedCast(v16.PaintedCast):
    def __init__(self):
        super().__init__()
        self.faces={k:WholeFace(k) for k in self.faces}
    def portrait(self,design,bg,t,shape,emotion):
        if design=='original_hero':
            return super().portrait(design,bg,t,shape,emotion)
        f=self.faces[design];im=f.frame(shape,t,emotion)
        # A natural mid-close rather than an extreme crop of a still mouth:
        # frame shoulders and head, not just mouth/nose. Artwork is one rig.
        s=2.95
        x=round(W/2-f.info['mouth'][0]*s+2.2*math.sin(t*1.7))
        y=178+round(2.5*math.sin(t*2.7+.2)+1.6*shape[1]/8)
        angle=.25*math.sin(t*2.1)+.13*math.sin(t*4.5)*shape[1]/8
        im=im.convert('RGBa').rotate(angle,Image.Resampling.BICUBIC,center=(im.width*.5,im.height*.79)).convert('RGBA')
        im=scale(im,(round(im.width*s),round(im.height*s)))
        # Bottom of the source painting stays below the frame; no neckline cut.
        y=max(y,H-im.height+3)
        bg=bg.filter(ImageFilter.GaussianBlur(7)).convert('RGBA')
        bg.alpha_composite(lighting(im,bg,x,y),(x,y))
        return bg.convert('RGB')
