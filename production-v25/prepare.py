"""Prepare the existing verified Band Kamra recordings and original score."""
import argparse,hashlib,json,math,sys,wave,textwrap
from pathlib import Path
import numpy as np
from scipy.io.wavfile import write
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'episode-bandbox'))
from score import score
FPS=30; SR=24000
# Shot changes driven by spoken beats. At most ~4 seconds per shot.
CUTS=[
 [('hook',1)],
 [('memory',.42),('photo',.36),('lonely',.22)],
 [('mother',1)],
 [('door',.36),('listen',.34),('latch',.30)],
 [('doorvoice',1)],
 [('relief',.36),('approach',.33),('grasp',.31)],
 [('warning',1)],
 [('reaction',1)],
 [('behind',.47),('reveal',.53)],
]
ROLES=['Tara','Narrator','Mother','Narrator','Father','Narrator','Mother','Narrator','Father']
def main():
 p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--out',required=True);a=p.parse_args()
 src=Path(a.source);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 if not (src/'alignment.json').exists():
  src=next(src.rglob('alignment.json')).parent
 data=json.loads((src/'alignment.json').read_text())['cues'];assert len(data)==9
 cues=[]; sounds=[];shots=[]; cursor=0
 for i,(c,parts,role) in enumerate(zip(data,CUTS,ROLES)):
  path=src/'voices'/Path(c['file']).name
  assert hashlib.sha256(path.read_bytes()).hexdigest()==c['source_sha256'],path
  with wave.open(str(path),'rb') as w:
   assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,SR,c['samples'])
   pcm=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768
  # Retain the original voice clock; normalize very gently only if needed.
  gain=min(1.35,.88/max(float(np.max(np.abs(pcm))),.001))
  pcm*=gain
  start=cursor+(2 if i==0 else 0); speechend=start+len(pcm)/800
  end=math.ceil(speechend)+(6 if i!=8 else 66)
  cue={**c,'role':role,'start_frame':start,'end_frame':end,'start':start/FPS,'end':speechend/FPS}
  cues.append(cue); sounds.append((start*800,pcm))
  elapsed=0
  for j,(kind,fraction) in enumerate(parts):
   n0=cursor+round((end-cursor)*elapsed)
   elapsed+=fraction
   n1=end if j==len(parts)-1 else cursor+round((end-cursor)*elapsed)
   shots.append({'index':len(shots),'kind':kind,'cue':i,'start_frame':n0,'end_frame':n1,'frames':n1-n0})
  cursor=end
 voice=np.zeros(cursor*800,np.float32)
 for n,pcm in sounds: voice[n:n+len(pcm)]=pcm
 music,fx=score(cursor/FPS,cues,voice)
 stereo=np.repeat(voice[:,None],2,axis=1)*.87+1.55*music+1.10*fx
 stereo*=min(1.,.96/max(float(np.max(np.abs(stereo))),.001))
 write(out/'mix.wav',SR,(stereo*32767).astype(np.int16))
 manifest={'fps':FPS,'frames':cursor,'duration':cursor/FPS,'cues':cues,'shots':shots,'mix_peak':float(np.max(np.abs(stereo))),'voice_rms':float(np.sqrt(np.mean(voice**2))),'music_rms':float(1.55*np.sqrt(np.mean(music**2))),'source':'8 cached Google Hindi recordings + final offline Vachik recording; prior original film score'}
 (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
 def time(t):
  h=int(t//3600);m=int(t//60)%60;s=t%60
  return f'{h}:{m:02d}:{s:05.2f}'
 def line(a,b,txt,style='Default'):
  return f'Dialogue: 0,{time(a)},{time(b)},{style},,0,0,0,,{txt}\n'
 ass='''[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,Noto Sans Devanagari,43,&H00FFFFFF,&H00FFFFFF,&H00120C0B,&H80000000,-1,0,0,0,100,100,0,0,1,2.5,1,2,42,42,208,1
Style: CTA,Noto Sans Devanagari,44,&H00F0E3D7,&H00FFFFFF,&H00120C0B,&H80000000,-1,0,0,0,100,100,0,0,1,2.5,1,2,42,42,200,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
'''
 for c in cues:
  # Keep short phrase chunks instead of a visually oversized whole sentence.
  words=c['text'].split();groups=[];buf=[]
  for w in words:
   buf.append(w)
   if len(buf)>=7 or (len(buf)>=3 and w.endswith(('।','!','?'))):groups.append(' '.join(buf));buf=[]
  if buf:groups.append(' '.join(buf))
  n=sum(len(x) for x in groups);t=c['start']
  for g in groups:
   e=t+(c['end']-c['start'])*len(g)/n;ass+=line(t,e,g);t=e
 ass+=line(cues[-1]['end']+.12,cursor/FPS-.08,'तुम किस पर भरोसा करोगे?\\Nभाग 2 के लिए कमेंट करो','CTA')
 (out/'captions.ass').write_text(ass)
 print(json.dumps({k:v for k,v in manifest.items() if k not in ('cues','shots')},ensure_ascii=False));print([(s['index'],s['kind'],s['frames']) for s in shots])
if __name__=='__main__':main()

