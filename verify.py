#!/usr/bin/env python3
"""Machine validation of the exported video, including decoded frames and audio."""
import argparse,json,subprocess
from pathlib import Path
import numpy as np
def call(args):return subprocess.check_output(args,stderr=subprocess.PIPE)
p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('--report');a=p.parse_args()
meta=json.loads(call(['ffprobe','-v','error','-count_frames','-show_streams','-show_format','-of','json',a.video]))
v=next(s for s in meta['streams'] if s['codec_type']=='video')
audio=next(s for s in meta['streams'] if s['codec_type']=='audio')
duration=float(meta['format']['duration'])
raw=call(['ffmpeg','-v','error','-i',a.video,'-map','0:v:0','-vf','scale=72:128,format=gray','-f','rawvideo','-'])
frames=np.frombuffer(raw,dtype=np.uint8).reshape(-1,128,72).astype(np.float32)
diff=np.abs(np.diff(frames,axis=0)).mean(axis=(1,2))
sound=np.frombuffer(call(['ffmpeg','-v','error','-i',a.video,'-map','0:a:0','-ar','16000','-ac','1','-f','s16le','-']),dtype='<i2').astype(np.float32)/32768
report={'video':Path(a.video).name,'duration_seconds':duration,'video_codec':v['codec_name'],'audio_codec':audio['codec_name'],'resolution':[v['width'],v['height']],'frame_rate':v['avg_frame_rate'],'decoded_frames':len(frames),'probe_frames':int(v['nb_read_frames']),'audio_duration_seconds':len(sound)/16000,'audio_rms_dbfs':round(float(20*np.log10(max(np.sqrt(np.mean(sound**2)),1e-12))),2),'audio_peak_dbfs':round(float(20*np.log10(max(np.max(np.abs(sound)),1e-12))),2),'changed_frame_pairs':int(np.sum(diff>0)),'frame_pairs':len(diff),'average_grayscale_frame_difference':round(float(diff.mean()),4),'decode_integrity':'PASS'}
report['checks']={'H264_AAC':v['codec_name']=='h264' and audio['codec_name']=='aac','portrait':abs(v['width']/v['height']-9/16)<.005,'video_frames':len(frames)==int(v['nb_read_frames']),'nonstatic':float(np.mean(diff>0))>.95,'audio_non_silent':np.sqrt(np.mean(sound**2))>.005,'audio_duration_matches':abs(len(sound)/16000-duration)<.15}
report['checks']={k:bool(v) for k,v in report['checks'].items()}
report['status']='PASS' if all(report['checks'].values()) else 'FAIL'
print(json.dumps(report,indent=2))
if a.report:Path(a.report).write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(report['status']!='PASS')
