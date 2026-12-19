"""Reusable sample-clock multi-actor bridge for the production storyboard renderer."""
import bisect,sys
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'v2'))
from story_render import pose,lantern,particles,lerp,smooth,W,H,clamp
from character import paint_actor
from visemes import Track,SHAPES
class SpeakerTimeline:
    def __init__(self,rows):
        self.rows=sorted(rows,key=lambda r:r['start_sample']);self.ends=[];self.tracks=[]
        for j,r in enumerate(self.rows):
            a,b=r['start_sample'],r['end_sample']
            if b<=a or j and a<self.ends[-1]:raise ValueError('Overlapping speaking cues')
            self.ends.append(b);self.tracks.append(Track(r['segments'],b-a))
    def sample(self,character,absolute_sample):
        i=bisect.bisect_right(self.ends,absolute_sample)
        if i>=len(self.rows):return 'REST','REST',SHAPES['REST']
        r=self.rows[i]
        if character!=r['character'] or absolute_sample<r['start_sample']:return 'REST','REST',SHAPES['REST']
        return self.tracks[i].sample(absolute_sample-r['start_sample'])

def draw_story_frame(scene,characters,local,absolute_sample,background,grain,timeline,seed):
    """Exact aligned mouth morphs over original V2 action/camera, including idle listeners."""
    im=background.copy();dur=scene['duration']
    for a in sorted(scene['cast'],key=lambda r:pose(r,local,dur)[0][1]):
        active=scene.get('prop',{}).get('owner')==a['character']
        _,_,morph=timeline.sample(a['character'],absolute_sample)
        hand,z=paint_actor(im,a,characters[a['character']],local,dur,morph,seed+int.from_bytes(a['character'].encode()[:2],'little'),active)
        if active:lantern(im,hand,z,lerp(*scene['prop']['glow'],smooth(local/dur)),absolute_sample/24000,seed)
    particles(im,scene,local,seed)
    a=np.asarray(im,dtype=np.float32);light=a.mean(axis=2)
    a+=grain[:,:,None]*(.73+(255-light)/115)[:,:,None]
    im=Image.fromarray(np.uint8(np.clip(a,0,255)))
    cam=scene['camera'];z=lerp(cam['from'],cam['to'],smooth(local/dur))
    w,h=im.size;cw,ch=round(w/z),round(h/z);cx,cy=cam['focus'];left=int(clamp(cx*w/W-cw/2,0,w-cw));top=int(clamp(cy*h/H-ch/2,0,h-ch))
    return im.crop((left,top,left+cw,top+ch)).resize((w,h),Image.Resampling.BICUBIC)
