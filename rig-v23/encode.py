"""Encode real V23 rendered frame sequence, preserving its source PCM check."""
import argparse,json,hashlib,subprocess,sys,wave
from pathlib import Path
from fractions import Fraction
from PIL import Image
import numpy as np
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'rig-v20-resume'))
from render import denoise_png_sequence,Speech
p=argparse.ArgumentParser();p.add_argument('--frames',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
a=p.parse_args();files=sorted(a.frames.glob('[0-9][0-9][0-9][0-9][0-9].png'));meta=json.loads((a.frames/'meta.json').read_text());trace=json.loads((a.frames/'trace.json').read_text())
n,fps=meta['frames'],meta['fps'];size=tuple(meta['dimensions'])
assert n==len(files)==len(trace) and all(r['frame']==i and abs(r['t']-i/fps)<1e-9 for i,r in enumerate(trace))
with wave.open(str(a.frames/'audio.wav'),'rb') as f:pcm=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2');rate=f.getframerate()
speech=Speech();start=round(.06*rate);assert np.array_equal(pcm[start:start+speech.samples],speech.pcm)
if meta['quality_method']=='ffmpeg-nlmeans-required':denoise_png_sequence(files);meta['quality_method']='ffmpeg-spatial-nlmeans'
hashes=set()
for f in files:
    with Image.open(f) as im:assert im.size==size;hashes.add(hashlib.sha256(im.convert('RGB').tobytes()).hexdigest())
assert len(hashes)==n
subprocess.run(['ffmpeg','-y','-v','error','-framerate',str(fps),'-i',str(a.frames/'%05d.png'),'-i',str(a.frames/'audio.wav'),'-c:v','libx264','-crf','18','-preset','fast','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(a.output)],check=True)
subprocess.run(['ffmpeg','-v','error','-i',str(a.output),'-f','null','-'],check=True)
res=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(a.output)]));v=next(s for s in res['streams'] if s['codec_type']=='video');au=next(s for s in res['streams'] if s['codec_type']=='audio')
assert int(v['nb_frames'])==n and Fraction(v['avg_frame_rate'])==fps
assert (v['width'],v['height'])==size and abs(float(v['duration'])-float(au['duration']))<=1/fps
meta.update(unique_frames=len(hashes),decode_ok=True,encoded_duration_seconds=float(v['duration']),encoded_audio_duration_seconds=float(au['duration']),source_bit_exact=True)
(a.frames/'qa.json').write_text(json.dumps(meta,indent=2));print(json.dumps(meta,indent=2))
