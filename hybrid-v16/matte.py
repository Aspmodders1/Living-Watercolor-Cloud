"""Premultiplied foreground extraction: remove both surrounding white and holes."""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import label,binary_dilation,binary_erosion,distance_transform_edt,gaussian_filter
def extract(image,background=None,threshold=10.):
    a=np.asarray(image.convert('RGB'),np.float32)
    if background is None:background=np.median(np.concatenate([a[0],a[-1],a[:,0],a[:,-1]]),axis=0)
    bg=np.array(background,dtype=np.float32)
    delta=np.linalg.norm(a-bg,axis=-1)
    # The flat backdrop may be enclosed between fingers, arm and torso or legs.
    # Do not fill holes. Keep white clothing whose pigment differs from backdrop.
    candidate=delta>threshold
    labs,n=label(candidate);counts=np.bincount(labs.ravel());counts[0]=0
    if not np.any(counts):raise ValueError('No foreground')
    keep=labs==counts.argmax()
    # Keep tiny detached details only within 2 pixels of the main foreground.
    keep|=candidate&binary_dilation(keep,iterations=2)
    solid=binary_erosion(keep,iterations=2)&(delta>threshold+8)
    if not solid.any():solid=keep&(delta>25.)
    # nearest clean opaque foreground, including the original pale fabric
    _,inds=distance_transform_edt(~solid,return_indices=True)
    fg=a[inds[0],inds[1]];v=fg-bg
    estimate=(np.sum((a-bg)*v,axis=-1)/np.maximum(1.,np.sum(v*v,axis=-1)))
    alpha=np.where(solid,1.,np.clip(estimate,0,1))
    alpha*=binary_dilation(keep,iterations=1)
    alpha[delta<5]=0.
    # Cloth colors must never retain the white contamination of partial edge pixels.
    unmix=np.divide(a-(1-alpha[:,:,None])*bg,alpha[:,:,None],out=fg.copy(),where=alpha[:,:,None]>.025)
    rgb=np.where(alpha[:,:,None]>.025,np.clip(unmix,0,255),fg)
    rgba=Image.fromarray(np.dstack([rgb,alpha*255]).astype('uint8'),'RGBA')
    return rgba,{'background':bg.tolist(),'opaque_background_pixels':int(np.sum((delta<5)&(alpha>.95))),'translucent_pixels':int(np.sum((alpha>0)&(alpha<1)))}
def trim(im,threshold=8):
    box=im.getchannel('A').point(lambda x:255 if x>threshold else 0).getbbox()
    if not box:raise ValueError('Empty asset')
    x0,y0,x1,y1=box;box=(max(0,x0-2),max(0,y0-2),min(im.width,x1+2),min(im.height,y1+2))
    return im.crop(box),box
def main():
    import argparse,json
    p=argparse.ArgumentParser();p.add_argument('atlas',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    cat=json.loads((Path(__file__).resolve().parents[1]/'hybrid-v15/catalog.json').read_text())
    src=Image.open(a.atlas).convert('RGB');w,h=src.size;report={}
    for i,(k,d) in enumerate(cat.items()):
        if k=='original_hero':continue
        x0,y0=i%5*w//5,i//5*h//2;box=(x0,y0,(i%5+1)*w//5,(i//5+1)*h//2)
        im,qa=extract(src.crop(box),[254,254,254]);im,bb=trim(im)
        target=a.out/f'{k}.webp';im.save(target,quality=94,method=6);qa['size']=list(im.size);qa['box']=list(bb);report[k]=qa
    (a.out/'matte-qa.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
