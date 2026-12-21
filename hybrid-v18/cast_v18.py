from pathlib import Path
import sys,math
from PIL import Image,ImageFilter,ImageEnhance
ROOT=Path(__file__).resolve().parent;REPO=ROOT.parent
sys.path.insert(0,str(REPO/'hybrid-v17'))
from cast_v17 import PaintedCast as V17,W,H,SHAPES,scale,lighting,old
from performance import PerformanceFace
from cinema_grade import grade
from director import camera
class PaintedCast(V17):
    def __init__(self):
        super().__init__()
        self.faces={k:PerformanceFace(k) for k in self.faces}
    def portrait18(self,design,bg,t,shape,emotion,duration,direction,silent):
        if design=='original_hero':
            return super().portrait(design,bg,t,shape,emotion)
        f=self.faces[design];im=f.frame(shape,t,emotion,duration,direction,silent)
        s=2.95
        x=round(W/2-f.info['mouth'][0]*s)
        y=max(178,H-round(im.height*s)+3)
        # Separate head deformations above; gentle shoulders/neck together.
        im=scale(im,(round(im.width*s),round(im.height*s)))
        bg=bg.filter(ImageFilter.GaussianBlur(8)).convert('RGBA')
        bg.alpha_composite(lighting(im,bg,x,y),(x,y))
        return bg.convert('RGB')
    def shot(self,scene,plan,shot,t,shape,spoken):
        local=max(0,t-shot.start)
        if shot.kind=='action':
            # Existing approved cup/walk path remains pixel-exact.
            return super().frame(scene,plan,local,None,SHAPES['REST'],shot.duration)
        if shot.subject:
            design=next(c['design'] for c in plan['cast'] if c['id']==shot.subject)
            is_speaker=shot.subject==spoken
            bg=self.bg[scene['location']]
            if scene.get('time')=='night':
                # Background falls further into darkness than the illuminated face.
                bg=ImageEnhance.Brightness(grade(bg,'night')).enhance(.59)
            im=self.portrait18(design,bg,local,shape if is_speaker else SHAPES['REST'],shot.emotion,shot.duration,shot.direction,not is_speaker)
        else:
            # V17 wide scene without triggering auto portrait. Original rigs
            # and contact shadows retained. Do not apply original night twice.
            wide={**scene,'shot':'wide','time':'day','action':'idle'}
            im=super().frame(wide,plan,local,None,SHAPES['REST'],shot.duration)
        return camera(grade(im,scene.get('time','day'),shot.emotion),local,shot)
