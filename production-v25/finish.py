"""Verify contiguous native shot frames and mux original voice/score and captions."""
import argparse,json,subprocess
from pathlib import Path
def run(*s):subprocess.run(s,check=True)
def probe(p):
 return json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_type,nb_read_frames,width,height,r_frame_rate,duration','-of','json',str(p)]))['streams']
def main():
 p=argparse.ArgumentParser();p.add_argument('--prepared',required=True);p.add_argument('--shots',required=True);p.add_argument('--out',required=True);a=p.parse_args()
 pre=Path(a.prepared).resolve();shots=Path(a.shots).resolve();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
 m=json.loads((pre/'manifest.json').read_text());files=[]
 for s in m['shots']:
  q=shots/f"shot-{s['index']:02d}.mp4";assert q.is_file(),q
  v=probe(q)[0];assert v['codec_type']=='video' and v['r_frame_rate']=='30/1' and int(v['nb_read_frames'])==s['frames'],(q,v,s)
  files.append(q)
 concat=out/'concat.txt';concat.write_text(''.join(f"file '{q}'\n" for q in files))
 final=out/'Band-Kamra-Part-1-V25.mp4'
 run('ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',str(concat),'-i',str(pre/'mix.wav'),'-vf',f"ass={pre/'captions.ass'}",'-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-r','30','-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest',str(final))
 streams=probe(final);vid=next(v for v in streams if v['codec_type']=='video');aud=next(v for v in streams if v['codec_type']=='audio')
 assert int(vid['nb_read_frames'])==m['frames'] and vid['r_frame_rate']=='30/1'
 assert vid['width']*16==vid['height']*9 and abs(float(vid['duration'])-float(aud['duration']))<.15
 run('ffmpeg','-v','error','-i',str(final),'-f','null','-')
 report={'verified':True,'native_frames':int(vid['nb_read_frames']),'fps':30,'duration_seconds':m['duration'],'resolution':[vid['width'],vid['height']],'shot_count':len(files),'audio_source':m['source'],'mix_peak':m['mix_peak'],'voice_rms':m['voice_rms'],'music_rms':m['music_rms'],'limitations':'Technical decode/clock check, not human-rated realism. Two base cast variants. Mother warning is visually offscreen because alignment needs review. Portrait is an original stylized keepsake.'}
 (out/'QA.json').write_text(json.dumps(report,indent=2));concat.unlink();print(json.dumps(report))
if __name__=='__main__':main()
