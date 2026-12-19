#!/usr/bin/env python3
"""Run a bounded render request and machine QA. Never executes input as shell."""
import argparse, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--request',type=Path,default=ROOT/'jobs/render-request.json')
    p.add_argument('--output',type=Path,default=ROOT/'output')
    a=p.parse_args()
    job=json.loads(a.request.read_text())
    allowed={'job','width','fps','duration','samples','seed','narration'}
    if set(job)-allowed: raise ValueError('Unknown render request keys')
    name=job.get('job','petal-demo')
    if not isinstance(name,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,40}',name):
        raise ValueError('Invalid job name')
    width=job.get('width',720); fps=job.get('fps',24)
    duration=job.get('duration',12); samples=job.get('samples',2); seed=job.get('seed',73)
    if width not in (360,540,720) or fps not in (12,24,30) or samples not in (1,2,3):
        raise ValueError('Choose supported width, FPS and samples')
    if type(duration) is not int or not 4<=duration<=60 or type(seed) is not int or not 0<=seed<=1000000:
        raise ValueError('Duration must be 4–60 seconds; seed 0–1000000')
    voice=job.get('narration',True)
    if type(voice) is not bool: raise ValueError('narration must be true or false')
    if voice and duration<12:raise ValueError('Included narration needs at least 12 seconds')
    if fps*duration*samples>4320:raise ValueError('Render exceeds prototype job budget')
    cfg=json.loads((ROOT/'demo.json').read_text());cfg.update(duration=duration,fps=fps,seed=seed)
    if not voice:cfg['narration']=[]
    # Move original narration with the stretched timeline, leaving space for full spoken cues.
    elif duration>12:
        for cue in cfg['narration']:cue['at']=round(cue['at']*duration/12,2)
    a.output.mkdir(parents=True,exist_ok=True)
    cfgpath=a.output/'effective-config.json';cfgpath.write_text(json.dumps(cfg,indent=2))
    video=a.output/(name+'.mp4')
    subprocess.run([sys.executable,str(ROOT/'render.py'),'--config',str(cfgpath),'--size',str(width),'--samples',str(samples),'--output',str(video)],check=True)
    subprocess.run([sys.executable,str(ROOT/'verify.py'),str(video),'--report',str(a.output/'QA.json')],check=True)
    print('Cloud render and QA passed:',video)
if __name__=='__main__':main()
