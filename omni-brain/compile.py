"""Compile a validated AI plan + real acoustic voice bundle for existing V25 renderer."""
import argparse,hashlib,json,math,wave
from pathlib import Path
import numpy as np
from brain import validate, VISIBLE, require
FPS=30;SR=24000;SPF=800
def readwav(path):
 with wave.open(str(path),'rb') as f:
  require(f.getsampwidth()==2 and f.getframerate()==SR and f.getnchannels()==1,'Source speech must be mono signed 16-bit 24kHz WAV')
  x=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(np.float32)/32768
 return x
def compile_plan(plan,source,out,bgm=None):
 p=validate(plan);source=Path(source);out=Path(out);out.mkdir(parents=True,exist_ok=True)
 bundle=json.loads((source/'alignment.json').read_text())['cues']
 require(len(bundle)==len(p['cues']),'Number of audio cues does not match script')
 cursor=0;cues=[];shots=[];audio=[];warnings=[]
 for i,(c,a) in enumerate(zip(p['cues'],bundle)):
  require(c['text']==a.get('text'),f'Audio script mismatch cue {i+1}')
  path=source/'voices'/Path(a['file']).name
  require(path.is_file(),f'Missing WAV cue {i+1}')
  require(hashlib.sha256(path.read_bytes()).hexdigest()==a.get('source_sha256'),f'Audio hash mismatch cue {i+1}')
  x=readwav(path);require(len(x)==a['samples'] and 0<len(x)<=SR*25,'Voice sample clock or length invalid')
  n0=cursor+(2 if i==0 else 0);n1=n0+math.ceil(len(x)/SPF)+(6 if i<len(bundle)-1 else 66)
  # The renderer receives exact original phoneme segment sample offsets.
  approved=a.get('alignment_mode')=='script-constrained-acoustic-ctc' and not a.get('review_required') and bool(a.get('segments'))
  dirs=list(c['shots'])
  for j,s in enumerate(dirs):
   if s in VISIBLE and not approved:
    dirs[j]='listen' if s=='hook' else 'warning';warnings.append({'cue':i+1,'reason':'unapproved visible mouth alignment; listener cutaway substituted'})
  cue={**a,'role':c['role'],'start_frame':n0,'end_frame':n1,'start':n0/FPS,'end':(n0*SPF+len(x))/SR}
  if not approved:cue.update(alignment_mode='offscreen-no-visible-mouth',segments=[],review_required=False)
  cues.append(cue);audio.append((n0*SPF,x))
  for j,s in enumerate(dirs):
   start=cursor+round((n1-cursor)*j/len(dirs));end=cursor+round((n1-cursor)*(j+1)/len(dirs))
   require(end>start,'Shot too short')
   shots.append({'index':len(shots),'kind':s,'cue':i,'start_frame':start,'end_frame':end,'frames':end-start})
  cursor=n1
 voice=np.zeros(cursor*SPF,np.float32)
 for start,x in audio:voice[start:start+len(x)]=x
 stereo=np.repeat(voice[:,None],2,axis=1)*.87;music_rms=0.
 if bgm:
  music=readwav(Path(bgm));require(len(music)>=len(voice),'Approved BGM must cover entire chapter')
  bed=music[:len(voice)]*.13;stereo+=bed[:,None];music_rms=float(np.sqrt(np.mean(bed**2)))
 stereo*=min(1,.96/max(.001,float(np.max(np.abs(stereo)))))
 with wave.open(str(out/'mix.wav'),'wb') as f:
  f.setnchannels(2);f.setsampwidth(2);f.setframerate(SR);f.writeframes((stereo*32767).astype('<i2').tobytes())
 manifest={'fps':FPS,'frames':cursor,'duration':cursor/FPS,'cues':cues,'shots':shots,'mix_peak':float(np.max(np.abs(stereo))),'voice_rms':float(np.sqrt(np.mean(voice**2))),'music_rms':music_rms,'source':'SHA256-verified user/project voice bundle; approved BGM if supplied','warnings':warnings}
 (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
 # Reuse V25 ASS caption styling, no guessed phoneme timestamps.
 def tm(t):return f'{int(t//3600)}:{int(t//60)%60:02d}:{t%60:05.2f}'
 ass="""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,Noto Sans Devanagari,43,&H00FFFFFF,&H00FFFFFF,&H00120C0B,&H80000000,-1,0,0,0,100,100,0,0,1,2.5,1,2,42,42,208,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
 for c in cues:
  words=c['text'].replace('{','(').replace('}',')').replace('\\','/').split();groups=[' '.join(words[i:i+7]) for i in range(0,len(words),7)];n=sum(len(s) for s in groups);t=c['start']
  for g in groups:
   e=t+(c['end']-c['start'])*len(g)/n;ass+=f'Dialogue: 0,{tm(t)},{tm(e)},Default,,0,0,0,,{g}\n';t=e
 ass+=f"Dialogue: 0,{tm(cues[-1]['end']+.12)},{tm(cursor/FPS-.08)},Default,,0,0,0,,आगे क्या होगा?\\Nअगले भाग के लिए कमेंट करो\n"
 (out/'captions.ass').write_text(ass)
 return manifest
def main():
 a=argparse.ArgumentParser();a.add_argument('--plan',type=Path,required=True);a.add_argument('--voice-source',type=Path,required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--bgm',type=Path);x=a.parse_args()
 m=compile_plan(json.loads(x.plan.read_text()),x.voice_source,x.out,x.bgm);print(json.dumps({k:v for k,v in m.items() if k not in ('cues','shots')},ensure_ascii=False))
if __name__=='__main__':main()
