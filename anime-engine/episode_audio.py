"""Exact existing dialogue, procedural wind/rain/steps/chimes only (no music)."""
import argparse,json,wave,hashlib
from pathlib import Path
import numpy as np
from episode_lip import RATE,pcm,sha
p=argparse.ArgumentParser();p.add_argument('--pack',default='voice-assets/lost-lantern');p.add_argument('--out',required=True);a=p.parse_args();pack=Path(a.pack);m=json.loads((pack/'voice-pack.json').read_text());N=m['clock']['duration_samples']
rng=np.random.default_rng(719);t=np.arange(N,dtype=np.float32)/RATE
# Soft broadband forest ambience with slow variation and stereo width.
noise=rng.normal(0,1,N).astype(np.float32)
# fixed bounded lowpass via moving-average convolution
wind=np.convolve(noise,np.ones(49,dtype=np.float32)/49,'same')*.020
rain=(rng.normal(0,.003,N).astype(np.float32))*((t>=20)&(t<40))
amb=(wind*(.7+.2*np.sin(t*.72))+rain).astype(np.float32)
voice=np.zeros(N,np.float32)
for c in m['clock']['cues']:
    path=pack/c['file'];assert sha(path)==c['sha256'];v=pcm(path);assert len(v)==c['length_samples'];s=c['start_sample'];voice[s:s+len(v)]+=v*.83
# gentle dry step transients, lantern pickup and wind blow-out; no tonal music.
for at in [1.1,1.8,2.5,3.2,10.2,10.65,11.1,11.55,20.4,21.1,22.0,22.7,23.6,24.3,25.2,26,27,28,40.7,41.5,42.4,43.2,45.1,45.9,46.8,48,50.1,50.7,51.25]:
    s=int(at*RATE);n=int(.13*RATE);env=np.exp(-np.arange(n)/(RATE*.031));amb[s:s+n]+=rng.normal(0,.012,n)*env
for at,amp,nsec in [(3.7,.035,.18),(29.75,.035,.65),(30.9,.021,.20),(49.3,.02,.18)]:
    s=int(at*RATE);n=int(nsec*RATE);env=np.exp(-np.arange(n)/(RATE*nsec*.26));amb[s:s+n]+=rng.normal(0,amp,n)*env
mask=np.minimum(1,np.abs(voice)*7);amb*=1-.65*mask
fade=np.minimum(np.minimum(t/.4,(60-t)/.5),1).clip(0,1)
left=(voice+amb)*fade;right=(voice+amb*.88)*fade
peak=max(float(np.max(np.abs(left))),float(np.max(np.abs(right))),1)
st=np.clip(np.column_stack((left,right))/peak,-.97,.97)
with wave.open(a.out,'wb') as f:f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE);f.writeframes((st*32767).astype('<i2').tobytes())
print('Audio seconds',N/RATE,'dialogue cues',len(m['clock']['cues']),'peak',float(np.max(np.abs(st))))
