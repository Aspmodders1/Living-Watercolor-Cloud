#!/usr/bin/env python3
"""Render a separate, silent facial performance QA clip, never a story release."""
import argparse, math, subprocess
from pathlib import Path
from articulated_rig import Renderer,W,H,FPS
from expression_rig import performance
DURATION=7
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    r=Renderer();dest=a.out/'Hybrid-V10-Expression-Test.mp4'
    ff=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-crf','18','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],stdin=subprocess.PIPE)
    try:
        for i in range(DURATION*FPS):
            t=(i+.5)/FPS
            frame=r.frame(13.45+.65*math.sin(t*1.2),face_override=performance(t))
            ff.stdin.write(frame.tobytes())
        ff.stdin.close()
        if ff.wait():raise RuntimeError('encoding failed')
    except BaseException:ff.kill();ff.wait();raise
    print(dest,flush=True)
if __name__=='__main__':main()
