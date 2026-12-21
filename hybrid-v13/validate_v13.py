from render_v13 import *
import sys
p=Path(sys.argv[1]);video=p/'Natural-Watercolor-V13-Smooth-Motion-QA.mp4'
probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(video)]))
v=next(s for s in probe['streams'] if s['codec_type']=='video');a=next(s for s in probe['streams'] if s['codec_type']=='audio')
assert (v['width'],v['height'])==(W,H) and v['r_frame_rate']=='30/1' and int(v['nb_frames'])==round(DURATION*FPS)
assert abs(float(probe['format']['duration'])-DURATION)<.1 and int(a['sample_rate'])==SR
subprocess.run(['ffmpeg','-v','error','-i',str(video),'-f','null','-'],check=True)
decoded=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(video),'-map','0:a:0','-f','s16le','-ac','1','-ar',str(SR),'-']),'<i2').astype(np.float32)/32768
s=ExpressiveSpeech();start=round(SPEECH_START*SR);end=start+s.total
corr=float(np.corrcoef(decoded[start:end],s.pcm)[0,1]);assert corr>.98,corr
trace=json.loads((p/'trace.json').read_text());assert len(trace)==round(DURATION*FPS)
assert all(x['frame']==i for i,x in enumerate(trace))
spoken=[x for x in trace if x['scene']=='speech']
for x in spoken:
    st=s.sample(x['time']+.5/FPS);assert x['phone']==st['phone'] and x['art']==st['art'] and x['sample']==st['sample']
prop=[x for x in trace if x['scene']=='prop'];assert all(x['cup_count']==1 for x in prop)
centers=np.array([x['cup_center'] for x in prop]);dist=np.linalg.norm(np.diff(centers,axis=0),axis=1)
switches=[i for i in range(1,len(prop)) if prop[i]['owner']!=prop[i-1]['owner']]
assert len(switches)==2
handoff=max(float(dist[i-1]) for i in switches);assert handoff<.5
side=[x for x in trace if x['scene']=='side'];errors=[]
for aa,bb in zip(side,side[1:]):
    for l in ('near_leg','far_leg'):
        if aa[l]['contact'] and bb[l]['contact']:
            errors.append(abs(aa[l]['ankle'][0]+aa['world_distance']-bb[l]['ankle'][0]-bb['world_distance']))
assert max(errors)<1.5
report={'status':'PASS','frames':len(trace),'duration_seconds':float(probe['format']['duration']),'fps':FPS,'resolution':[W,H],
'encoded_audio_correlation_with_cleaned_voice':round(corr,6),'cleaned_voice_correlation_with_original':round(float(np.corrcoef(s.source.pcm,s.pcm)[0,1]),6),
'original_voice_peak_adjacent_sample_change':float(np.max(abs(np.diff(s.source.pcm)))),'cleaned_voice_peak_adjacent_sample_change':float(np.max(abs(np.diff(s.pcm)))),
'max_side_stance_ankle_drift_per_frame_at_source_scale':round(max(errors),6),
'max_cup_center_displacement_per_frame_at_source_scale':round(float(max(dist)),6),
'max_cup_ownership_switch_displacement_at_source_scale':round(handoff,6),
'coverage':sorted(set(x['scene'] for x in trace)),
'speech_effects':'no added music or impacts during dialogue; quiet REST intervals faded to silence',
'limitations':['2D authored rig, not a universal walk model; low-angle side pant/foot distortion can occur at overlaps','front and rear interpolated paintings may still show minor shoe/limb shape changes','cup action is dedicated to this prop; water is not simulated','1.94 second cached utterance; acoustic alignment and voice restoration are objective, no independent human listening score','pair/hand/emotion carry-over scenes retain V12 contact cuts']}
(p/'ffprobe.json').write_text(json.dumps(probe,indent=2));(p/'qa-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
