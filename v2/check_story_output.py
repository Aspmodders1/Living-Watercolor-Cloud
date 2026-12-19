"""Verify duration, dialogue cue coverage and subtitle/audio streams for cloud story."""
import argparse,json,subprocess
from pathlib import Path
def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--allow-preview',action='store_true');a=p.parse_args()
    d=a.output;s=json.loads((d/'story-compiled.json').read_text());qa=json.loads((d/'QA.json').read_text());cues=json.loads((d/'speech-timing.json').read_text())
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',d/'lost-lantern.mp4']))
    src='debug-preview' if a.allow_preview else 'espeak-ng/Hindi'
    checks={'video_QA':qa['status']=='PASS','duration':abs(qa['duration_seconds']-s['duration'])<.1,'exact_frame_count':qa['decoded_frames']==s['duration']*s['fps'],
      'cue_count':len(cues)==len(s['dialogue_timeline']),'speech_source':all(c['source']==src for c in cues),
      'cue_timing':all(c['mouth_envelope_samples']>0 and c['actor']==b['character'] and abs(c['start']-b['absolute_at'])<.011 and 0<c['duration']<=b['max']+.005 for c,b in zip(cues,s['dialogue_timeline'])),
      'subtitle_track':any(x['codec_type']=='subtitle' and x.get('tags',{}).get('language')=='hin' for x in probe['streams'])}
    result={'title':s['title'],'scenes':len(s['scenes']),'characters':len(s['characters']),'speech_cues':len(cues),'speech_seconds':round(sum(q['duration'] for q in cues),2),'duration_seconds':s['duration'],'checks':checks,'status':'PASS' if all(checks.values()) else 'FAIL'}
    (d/'story-QA.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
    if result['status']!='PASS':raise SystemExit(1)
if __name__=='__main__':main()
