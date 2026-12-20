"""No-media V8 QA, using real existing PCM as timing fixtures only, not narrator auditions."""
import argparse,copy,json,math,tempfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'cinema-v7'),str(ROOT/'motion-v6'),str(ROOT/'studio'),str(ROOT/'character-engine'),str(ROOT/'v3'),str(ROOT/'lip-sync'),str(ROOT/'v2'),str(ROOT/'voice-lab')]
from storytelling import parse_script,validate_story,cues,role,NARRATOR
from speech_clock import schedule,proposed
from story import compile_chapter
from pipeline import read_json,dump,RATE
from scene_bridge import SpeakerTimeline
from natural_motion import NaturalDirector
from collision import preflight
from framing import CameraTrack
from soundstage import mix
from transitions import choose
from visemes import SHAPES
import numpy as np
SOURCE=read_json(ROOT/'character-engine/demo-alignment.json')
def fixture():
    # Same exact source text and PCM for every test. These old dialogue takes
    # only exercise switching/clock, never presented as a newly performed narrator.
    sc='वाचन: चालू\nवाचक-आवाज़: महिला\nस्थान: बगीचा\nपात्र: तारा, आरव\nवाचक [भावुक]: कभी-कभी छोटी सी रोशनी भी रास्ता दिखा देती है।\nतारा [दयालु]: डरो मत। मैं तुम्हारे साथ चलूँगी।\nविराम: 0.6\nवाचक [रहस्य]: देखो, जुगनू! वे बस्ती की ओर जा रहे हैं।\nस्थान: कमरा\nपात्र: तारा\nवाचक [शांत]: कभी-कभी छोटी सी रोशनी भी रास्ता दिखा देती है।\nस्थान: रास्ता\nपात्र: आरव\nआरव [चिंतित]: यह मेरी लालटेन है! मैं रास्ता भूल गया हूँ।'
    raw,cat=parse_script(sc)
    index={r['text']:r for r in SOURCE['cues']};al=[]
    for s in raw['scenes']:
        for q in cues(s):
            r=copy.deepcopy(index[q['text']])
            if role(q)=='narrator':r.update(segments=[],narrator_gender='female',emotion=q['emotion'],timing_fixture_only=True)
            r.update(id=q['id'],scene_id=s['id'],character=q['character'],role=role(q));al.append(r)
    return raw,cat,{**SOURCE,'cues':al}

def run(out):
    raw,cat,al=fixture();reports=[];speech=[];counts={'narrator_frame_samples':0,'dialogue_frame_samples':0,'actor_samples_during_narration':0,'mouth_mismatches':0,'visible_speaker_nonrest_samples':0}
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'catalog.json';dump(f,cat);total=0;previous=None
        for group in validate_story(raw):
            cfg,b=compile_chapter(raw,group,f);ids={s['id'] for s in group};rows,n,clock=schedule(cfg,{**al,'cues':[r for r in al['cues'] if r['scene_id'] in ids]},b,True)
            timeline=SpeakerTimeline([r for r in rows if role(r)=='character']);ds=[];cam=[];edits=[]
            for sc in cfg['scenes']:
                d=NaturalDirector(sc,sc['rows'],cfg['characters'],cfg['seed']);ds.append(d);preflight(sc,d,hz=30,timeline=timeline)
                cam.append({'scene':sc['id'],**CameraTrack(sc,d,timeline,hz=16).audit(hz=30)})
                edits.append({'scene':sc['id'],**choose(previous,{**sc,'rows':sc['speech_rows']})});previous=sc
                for j in range(round(sc['duration']*120)):
                    t=(j+.5)/120;sample=sc['start_sample']+round(t*RATE);live=next((r for r in sc['speech_rows'] if r['start_sample']<=sample<r['end_sample']),None)
                    states=d.scene_states(t,sample,timeline)
                    if live:
                        if role(live)=='narrator':counts['narrator_frame_samples']+=1
                        else:counts['dialogue_frame_samples']+=1
                    for cid,s in states.items():
                        if live and role(live)=='narrator':counts['actor_samples_during_narration']+=1
                        _,v,m=timeline.sample(cid,sample)
                        if s['viseme']!=v or not np.array_equal(s['mouth'],m):counts['mouth_mismatches']+=1
                        if not live or cid!=live['character']:
                            if s['viseme']!='REST' or not np.array_equal(s['mouth'],SHAPES['REST']):counts['mouth_mismatches']+=1
                        elif s['viseme']!='REST':counts['visible_speaker_nonrest_samples']+=1
            _,sound=mix(cfg,rows,n,ds)
            for r in rows:
                speech.append({'id':r['id'],'scene':r['scene_id'],'role':role(r),'speaker':'वाचक' if role(r)=='narrator' else cfg['characters'][r['character']]['name'],'text':r['text'],'start_sample':r['start_sample']+total,'end_sample':r['end_sample']+total,'emotion':r.get('emotion')})
            reports.append({'clock':clock,'camera':cam,'edits':edits,'sound':sound});total+=n
    overlap=max([0]+[a['end_sample']-b['start_sample'] for a,b in zip(speech,speech[1:])])
    # explicit 0.6 second pause + narrator/character gap of 0.23
    pause=next(b['start_sample']-a['end_sample'] for a,b in zip(speech,speech[1:]) if a['role']=='character' and b['role']=='narrator')
    ok=overlap==0 and pause==round(.83*RATE) and counts['mouth_mismatches']==0 and counts['visible_speaker_nonrest_samples']>0 and all(r['sound']['status']=='PASS' and all(c['status']=='PASS' for c in r['camera']) for r in reports)
    report={'status':'PASS' if ok else 'FAIL','engine':'V8','sample_rate':RATE,'overlap_samples':overlap,'intentional_pause_ms':pause/RATE*1000,'counts':counts,'speech_timeline':speech,'chapters':reports,
        'source':'Exact cached Hindi recordings as timing-only fixtures, not a new narrator voice performance','fresh_voice_generated':False,'video_rendered':False,'audio_file_rendered':False,'human_voice_review_required':True}
    dump(out/'V8-storytelling-QA.json',report)
    # Human-readable plan example using original newly authored text, no audio data.
    example='''शीर्षक: जंगल की आहट
वाचन: चालू
वाचक-आवाज़: पुरुष
स्थान: जंगल
पात्र: राम
वाचक [रहस्य]: राम ने जंगल में अजीब सी आहट सुनी। उसने रुककर पूछा...
राम [चिंतित]: कौन है वहाँ?
विराम: 0.6
वाचक [डर]: फिर अचानक सब शांत हो गया।
स्थान: कमरा
पात्र: राम
वाचक [गंभीर]: राम घर लौट आया, मगर उस रात की बात नहीं भूला।'''
    (out/'V8-example-script.txt').write_text(example+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'counts':counts,'speech_cues':len(speech),'overlap_samples':overlap,'intentional_pause_ms':report['intentional_pause_ms']},indent=2))
    if not ok:raise RuntimeError('V8 narration QA failed')
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);run(a.out)
if __name__=='__main__':main()
