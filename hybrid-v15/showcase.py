"""Focused, silent QA reel: corrected cup action + every new cast member."""
import argparse,subprocess,json
from pathlib import Path
from PIL import Image
from refine_cup import Engine
from story_cast import PaintedCast,CAT,LOCATIONS,W,H
def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 e=Engine();paint=PaintedCast();o=a.out/'Living-Watercolor-V15-Cast-and-Cup.mp4';cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','60','-i','-','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(o)]
 with subprocess.Popen(cmd,stdin=subprocess.PIPE) as ff:
    for i in range(348):
        f,_=e.frame(10+i/60);ff.stdin.write(f.resize((W,H),Image.Resampling.LANCZOS).tobytes())
    print('Cup rendered',flush=True)
    ds=list(CAT);places=['village','school','home','courtyard','clinic']
    for i in range(5):
        cast=[{'id':k,'name':CAT[k]['name'],'design':k} for k in ds[i*2:i*2+2]]
        plan={'cast':cast};sc={'location':places[i],'cast':[k['id'] for k in cast],'shot':'wide'}
        for j in range(48):
            f=paint.frame(sc,plan,j/30);v=f.tobytes();ff.stdin.write(v);ff.stdin.write(v)
        print('Cast pair',i+1,flush=True)
    ff.stdin.close()
    if ff.wait():raise RuntimeError('FFmpeg failed')
 subprocess.run(['ffmpeg','-v','error','-i',str(o),'-f','null','-'],check=True)
 print(o)
if __name__=='__main__':main()
