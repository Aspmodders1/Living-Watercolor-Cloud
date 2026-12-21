import json, sys, subprocess, pathlib
p=pathlib.Path(sys.argv[1]);v=p/'Natural-Watercolor-V14-Natural-Motion.mp4';rows=json.loads((p/'trace.json').read_text())
probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate,nb_frames,duration','-of','json',str(v)]))['streams'][0]
assert int(probe['nb_frames'])==len(rows)
assert probe['width']==720 and probe['height']==1280
assert probe['r_frame_rate']=='60/1'
assert len(rows)==648
subprocess.run(['ffmpeg','-v','error','-i',str(v),'-f','null','-'],check=True)
side=[r for r in rows if r['scene']=='side'];cup=[r for r in rows if r['scene']=='prop']
assert len(side)==120 and len(cup)==348
assert len({r['gait_phase'] for r in side})==120
assert len({r['time'] for r in cup})==348
assert max(max(r['near_leg']['reach_error'],r['far_leg']['reach_error']) for r in side)<.001
assert all(r['cup_count']==1 and r['hand_scale']==1 for r in cup)
report=dict(status='PASS',video=probe,native_side_frames=len(side),native_cup_frames=len(cup),approved_face='30 fps source duplicated at 60 fps; original audio unchanged',notes='Painted 2D/2.5D geometry. Not a photorealistic 3D animation or fluid simulation.')
(p/'qa-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
