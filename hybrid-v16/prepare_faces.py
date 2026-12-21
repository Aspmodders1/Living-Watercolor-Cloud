"""Build original painted speech keys. Manually registered mouth landmarks."""
import sys,json
from pathlib import Path
from PIL import Image
import numpy as np
from matte import extract
ROOT=Path(__file__).resolve().parent
IDS=list(json.loads((ROOT.parent/'hybrid-v15/catalog.json').read_text()))[:10]
COORDS=[
[[(162,131),(427,135),(694,133),(959,131)],[(162,414),(429,416),(693,417),(959,412)],[(163,690),(429,695),(695,695),(964,693)],[(164,972),(428,977),(695,981),(959,977)],[(166,1268),(429,1268),(692,1269),(959,1268)]],
[[(165,143),(430,145),(695,145),(960,143)],[(178,421),(442,424),(709,424),(975,420)],[(171,702),(434,703),(694,704),(960,703)],[(174,981),(432,981),(700,981),(964,981)],[(164,1255),(431,1260),(695,1260),(967,1258)]]]
# Dimensions of painted lip aperture after visual landmark inspection; widths and
# heights are full extents, not radii. Actual images retain their detailed texture.
SIZES=[
[(35,2),(39,18),(15,18),(38,9)],[(39,2),(44,17),(16,17),(42,10)],
[(32,2),(36,17),(14,15),(35,8)],[(33,2),(39,19),(15,17),(38,10)],
[(34,2),(39,17),(14,15),(36,8)],[(38,2),(42,18),(15,15),(40,9)],
[(33,2),(38,16),(14,15),(36,9)],[(38,2),(42,19),(14,16),(40,9)],
[(33,2),(38,17),(14,15),(36,8)],[(39,2),(43,18),(14,16),(42,9)]]
def main(paths):
    out=ROOT/'assets/faces';out.mkdir(parents=True,exist_ok=True);catalog={}
    for sheet,path in enumerate(paths):
        im=Image.open(path).convert('RGB');w,h=im.size
        for row in range(5):
            k=IDS[sheet*5+row];points=COORDS[sheet][row];x,y=points[0]
            x0=0;y0=row*h//5;x1=w//4;y1=(row+1)*h//5
            cell=im.crop((x0,y0,x1,y1));a=np.asarray(cell);bg=np.median(np.concatenate([a[:35,:24].reshape(-1,3),a[:35,-24:].reshape(-1,3)]),axis=0)
            base,qa=extract(cell,bg,threshold=18.)
            base.save(out/f'{k}-base.webp',quality=96,method=6)
            # Shared 112x84 lower-face domain, avoiding eyes and retaining the
            # actual artist-painted lips, jaw and nearby cheeks.
            for key,(cx,cy) in zip(('rest','aa','oo','ee'),points):
                patch=im.crop((cx-56,cy-38,cx+56,cy+46))
                patch.save(out/f'{k}-{key}.webp',quality=98,method=6)
            catalog[k]={'mouth':[x-x0,y-y0],'apertures':SIZES[sheet*5+row],'base_size':list(base.size),'matte':qa}
    (out/'catalog.json').write_text(json.dumps(catalog,indent=2))
if __name__=='__main__':main(sys.argv[1:])
