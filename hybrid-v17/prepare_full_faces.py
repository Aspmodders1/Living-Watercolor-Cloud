"""Offline, full portrait extraction and registration. No mouth patches."""
import sys,json,math
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter,map_coordinates,zoom
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'hybrid-v16'))
from prepare_faces import IDS,COORDS,SIZES
from matte import extract
# Relative neutral eye-centres, measured from the reference artworks.
# x is relative to the neutral mouth-centre, y is relative to its height.
EYE_DY=[(0, 0), (-1, -1), (-3, -3), (-1, -1), (-3, -3), (-4, -4), (0, 0), (0, 0), (-1, -1), (-1, -1)]
EYES=[
[(-25,-43),(19,-43)],[(-24,-45),(21,-45)],
[(-24,-35),(19,-35)],[(-23,-39),(21,-39)],
[(-25,-49),(19,-48)],[(-25,-47),(19,-47)],
[(-24,-49),(20,-49)],[(-26,-49),(20,-49)],
[(-24,-45),(20,-45)],[(-25,-48),(20,-48)]]
LIPS=[[[132, 130.5, 33, 2], [131.5, 132, 32, 9], [130, 133.5, 17, 6], [131, 132, 35, 6]], [[130.5, 134.5, 36, 2], [130, 137, 35, 9], [130.5, 138, 20, 7], [131, 136, 37, 7]], [[132.5, 129.5, 36, 2], [131, 132.5, 33, 10], [131, 133, 17, 5], [132, 131, 34, 6]], [[134, 131.5, 35, 2], [132, 134.5, 33, 10], [133, 135, 13, 5], [133, 133, 35, 6]], [[130, 135, 39, 3], [128.5, 138, 36, 9], [129, 139, 23, 5], [130, 136, 36, 6]], [[132, 143, 36, 2], [131, 145, 37, 10], [130, 145, 18, 7], [129, 143, 35, 6]], [[121, 140.5, 33, 2], [126.5, 145.5, 42, 12], [128, 145, 29, 7], [127, 143, 36, 6]], [[132, 142, 36, 2], [129, 143, 37, 10], [123, 144, 18, 7], [123, 143, 35, 6]], [[129.5, 137.5, 42, 4], [128.5, 142, 38, 9], [129.5, 141.5, 24, 6], [129, 140, 39, 6]], [[135, 136, 47, 3], [133.5, 139.5, 42, 10], [135, 139.5, 29, 6], [134, 138, 42, 7]]]
def gray(im):
    a=np.asarray(im.convert('RGB'),np.float32)/255
    return .299*a[:,:,0]+.587*a[:,:,1]+.114*a[:,:,2]
def lk_flow(base,donor):
    """Regularised multiscale dense correspondence of whole artworks."""
    h,w=base.shape;flow=None
    for fac in (.5,1):
        H,W=round(h*fac),round(w*fac)
        b=zoom(base,(H/h,W/w),order=1);d=zoom(donor,(H/h,W/w),order=1)
        yy,xx=np.mgrid[:H,:W].astype(np.float32)
        if flow is None:flow=np.zeros((2,H,W),np.float32)
        else:
            old=flow.shape[1:];flow=np.stack([zoom(flow[0],(H/old[0],W/old[1]),order=1)*H/old[0],zoom(flow[1],(H/old[0],W/old[1]),order=1)*W/old[1]])
        dy,dx=np.gradient(gaussian_filter(d,.9))
        ref=gaussian_filter(b,.9)
        for _ in range(12):
            y=yy+flow[0];x=xx+flow[1]
            warped=map_coordinates(d,[y,x],order=1,mode='nearest')
            iy=map_coordinates(dy,[y,x],order=1,mode='nearest')
            ix=map_coordinates(dx,[y,x],order=1,mode='nearest')
            err=ref-gaussian_filter(warped,.9)
            def g(a):return gaussian_filter(a,3.0)
            a=g(ix*ix)+.0004;c=g(iy*iy)+.0004;bb=g(ix*iy)
            u=g(ix*err);v=g(iy*err);det=a*c-bb*bb
            ddx=(c*u-bb*v)/det;ddy=(a*v-bb*u)/det
            flow[0]=gaussian_filter(flow[0]+.65*np.clip(ddy,-1.75,1.75),1.2)
            flow[1]=gaussian_filter(flow[1]+.65*np.clip(ddx,-1.75,1.75),1.2)
            flow=np.clip(flow,-14*fac,14*fac)
    return flow
def mouth_geometry(flow,center0,center1,ap0,ap1):
    """Guide full-face correspondence through actual lip corners and jaw.
    Smooth Gaussian residual correction, not any source RGB mouth patch."""
    y,x=np.mgrid[:flow.shape[1],:flow.shape[2]].astype(np.float32)
    cx,cy=center0;dx,dy=np.array(center1)-np.array(center0)
    w0,h0=ap0;w1,h1=ap1
    # Direct semantic mapping of actual corners, upper/lower lip and chin,
    # with robust broad support. The optical flow is retained outside the mouth.
    points=np.array([[cy,cx-w0/2],[cy,cx+w0/2],[cy-h0/2,cx],[cy+h0/2,cx]],float)
    targets=np.array([[cy+dy,cx+dx-w1/2],[cy+dy,cx+dx+w1/2],[cy+dy-h1/2,cx+dx],[cy+dy+h1/2,cx+dx]],float)
    # Closed upper/lower lip landmarks are nearly coincident. Use a minimum
    # core spacing and interpolate geometry instead of amplifying one pixel.
    points[2,0]=cy-max(2.,h0/2);points[3,0]=cy+max(2.,h0/2)
    residual=targets-points-np.stack([map_coordinates(flow[i],points.T,order=1,mode='nearest') for i in range(2)],axis=1)
    # Gaussian RBF with fixed width, taper smoothly around the entire jaw.
    d2=((points[:,None,:]-points[None,:,:])**2).sum(-1)
    K=np.exp(-d2/(2*10**2))+.08*np.eye(len(points))
    coef=np.linalg.solve(K,residual)
    for (py,px),c in zip(points,coef):
        g=np.exp(-((x-px)**2+(y-py)**2)/(2*10**2))
        flow+=c[:,None,None]*g
    return np.clip(flow,-18,18)
def run(paths):
    out=ROOT/'assets';out.mkdir(exist_ok=True);catalog={}
    for s,path in enumerate(paths):
        im=Image.open(path).convert('RGB');w,h=im.size
        for row in range(5):
            i=s*5+row;k=IDS[i];centers=COORDS[s][row];cy0=row*h//5;cy1=(row+1)*h//5
            # Fixed column spacing; do NOT recentre individual lips vertically.
            # Jaw and whole-face pose differences are meaningful.
            x0=centers[0][0]-132;cells=[];poses=[];local=[]
            for c,(cx,cy) in enumerate(centers):
                left=x0+c*266;cell=im.crop((left,cy0,left+264,cy1));cells.append(cell)
                local.append([cx-left,cy-cy0])
                a=np.asarray(cell);bg=np.median(np.concatenate([a[:28,:18].reshape(-1,3),a[:28,-18:].reshape(-1,3)]),axis=0)
                cut,_=extract(cell,bg,threshold=18.)
                cut.save(out/f'{k}-{c}.webp',quality=96,method=5);poses.append(cut)
            b=gray(cells[0]);flows=[np.zeros((2,*b.shape),np.float32)]
            for c in range(1,4):
                f=lk_flow(b,gray(cells[c]));f=mouth_geometry(f,local[0],local[c],SIZES[i][0],SIZES[i][c])
                flows.append(f)
            # Store a 4-pixel correspondence grid (quantized 1/6px) to avoid recomputing
            # image registration on every story render. Smooth upsample in rig.
            f=np.clip(np.round(np.array(flows,dtype=np.float32)[:,:,::4,::4]*6),-127,127).astype(np.int8)
            np.savez_compressed(out/f'{k}-flow.npz',flow=f)
            mx,my=local[0];catalog[k]={'mouth':[mx,my],'eyes':[[mx+dx,my+dy+ddy] for (dx,dy),ddy in zip(EYES[i],EYE_DY[i])],'apertures':SIZES[i],'lips':LIPS[i],'size':list(cells[0].size)}
            print(k,'registered 4 full paintings',flush=True)
    (out/'catalog.json').write_text(json.dumps(catalog,indent=2))
if __name__=='__main__':run(sys.argv[1:])
