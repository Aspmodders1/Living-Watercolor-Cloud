from render_v12 import *
import sys
p=Path(sys.argv[1]);video=p/'Natural-Watercolor-V12-Interaction-QA.mp4'
probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(video)]))
v=next(s for s in probe['streams'] if s['codec_type']=='video');a=next(s for s in probe['streams'] if s['codec_type']=='audio')
assert (v['width'],v['height'])==(W,H) and v['r_frame_rate']=='30/1' and int(v['nb_frames'])==round(DURATION*FPS)
assert abs(float(probe['format']['duration'])-DURATION)<.1
assert int(a['sample_rate'])==SR
subprocess.run(['ffmpeg','-v','error','-i',str(video),'-f','null','-'],check=True)
decoded=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(video),'-map','0:a:0','-f','s16le','-ac','1','-ar',str(SR),'-']),'<i2').astype(np.float32)
speech=Speech();start=round(SPEECH_START*SR)
corr=float(np.corrcoef(decoded[start:start+speech.total],speech.pcm)[0,1]);assert corr>.95,corr
trace=json.loads((p/'trace.json').read_text());assert len(trace)==round(DURATION*FPS)
assert all(x['frame']==i for i,x in enumerate(trace))
spoken=[x for x in trace if x['scene']=='speech' and x['phone']!='REST'];assert spoken
for x in spoken:
    st=speech.sample(x['frame']/FPS+.5/FPS);assert x['phone']==st['phone'] and x['art']==st['art']
report={'status':'PASS','frames':len(trace),'duration_seconds':float(probe['format']['duration']),'fps':FPS,'resolution':[W,H],'audio_correlation_with_aligned_source':round(corr,6),'coverage':sorted(set(x['scene'] for x in trace)),'speech_phones':sorted(set(x['phone'] for x in spoken)),'visual_review_scope':'key and intermediate contact sheets; not human perceptual ground truth','known_limitations':['authored pair and prop keys, not universal IK','hug and topology-changing object contacts use cuts','eight painted viseme groups for 21 phoneme classes','front/rear four keys per gait, side eight keys','24 kHz source acoustic alignment is machine-estimated']}
(p/'ffprobe.json').write_text(json.dumps(probe,indent=2));(p/'qa-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
