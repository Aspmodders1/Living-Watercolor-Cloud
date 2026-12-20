"""Fresh Google voice audition; separate from production renderer until approved."""
import argparse,hashlib,json,os,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
# Import the exact V8 audio-only script and assembly from the previous Svara audition.
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location('v8_audition',ROOT/'narrator-audition/demo.py');v8=module_from_spec(spec);spec.loader.exec_module(v8)
sys.path.insert(0,str(ROOT/'voice-google'))
from google_tts import generate,GoogleTTSError,MODEL
from storytelling import parse_script,cues,role
from audition import natural_master,accepted,measure,assess,wav_read,wav_save,invoke,RATE
from story import compile_chapter,dump
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    out=a.out;out.mkdir(exist_ok=True,parents=True);takes=out/'takes';takes.mkdir(exist_ok=True)
    raw,cat=parse_script(v8.SCRIPT,width=360);dump(out/'catalog.json',cat);(out/'script.txt').write_text(v8.SCRIPT,encoding='utf-8')
    records=[];selected={};last=0;error=None
    for sc in raw['scenes']:
        for q in cues(sc):
            # Exactly five fresh API requests maximum. Slow cadence avoids burst quota.
            # Any API error stops further calls rather than retrying or switching models.
            if last:time.sleep(max(0,21-(time.monotonic()-last)))
            nar=role(q)=='narrator';voice='Charon' if nar else 'Kore'
            print('Generate:',q['id'],role(q),voice,q['emotion'],flush=True)
            try:
                last=time.monotonic();data=generate(q['text'],voice,q['emotion'],role(q))
            except GoogleTTSError as e:
                error={'status':e.status,'reason':e.kind,'cue':q['id'],'successful_cues':len(records)};dump(out/'connection-QA.json',error);print(str(e),flush=True);break
            base=takes/(q['id']+'-raw.wav');base.write_bytes(data)
            x,sr=wav_read(base);dst=takes/(q['id']+'.wav')
            rec=natural_master(x,dst)
            y,sr=wav_read(dst)
            if sr!=RATE or not rec['technical_pass']:raise RuntimeError('Technical sound quality check failed for '+q['id'])
            selected[q['id']]=y;records.append({'id':q['id'],'text':q['text'],'role':role(q),'voice':voice,'emotion':q['emotion'],'selected':rec,'sha256':hashlib.sha256(dst.read_bytes()).hexdigest(),'file':str(dst.relative_to(out))})
            dump(out/'progress.json',records);print('Accepted PCM:',q['id'],rec['duration_s'],flush=True)
        if error:break
    if error:raise SystemExit('API stopped; no additional calls made.')
    dump(out/'connection-QA.json',{'status':'PASS','model':MODEL,'successful_cues':len(records),'api_key_exported':False})
    cfg,_=compile_chapter(raw,raw['scenes'],out/'catalog.json')
    dry,mixed,rows,clock,sound=v8.assemble(cfg,selected)
    for name,w in [('Living-Watercolor-Google-Voice-Only',dry),('Living-Watercolor-Google-Narrator-Demo',mixed)]:
        wav=out/(name+'.wav');wav_save(wav,w,RATE)
        invoke(['ffmpeg','-y','-loglevel','error','-i',wav,'-c:a','libmp3lame','-b:a','128k',out/(name+'.mp3')]);wav.unlink()
    report={'status':'TECHNICAL_PASS','model':MODEL,'fresh_voice_generated':True,'video_rendered':False,'duration_seconds':len(dry)/RATE,'clock':clock,'soundstage':sound,'takes':records,'recognition':'pending','human_listening_required':True,'estimated_api_request_limit':5,'note':'Named prebuilt voices Charon and Kore; Google TTS audition only, no production provider switch.'}
    dump(out/'Google-audio-demo-QA.json',report)
    # Run local ASR only; never send the generated audio or key back to another API.
    try:
        from faster_whisper import WhisperModel
        asr=WhisperModel('large-v3-turbo',device='cpu',compute_type='int8',cpu_threads=min(4,os.cpu_count() or 1),num_workers=1)
        for r in records:
            path=out/r['file'];seg,_=asr.transcribe(str(path),language='hi',task='transcribe',beam_size=5,condition_on_previous_text=False,temperature=0)
            r['selected']['recognition']=assess(r['text'],' '.join(s.text.strip() for s in seg).strip());r['selected']['attempt']=1
            r['recognition_pass']=accepted(r['selected'])
            print(r['id'],'ASR',r['selected']['recognition'],flush=True)
        report['recognition']='PASS' if all(r['recognition_pass'] for r in records) else 'REVIEW_REQUIRED'
    except Exception as e:
        # ASR failure does not destroy a completed audio demo, nor expose a traceback.
        report['recognition']='NOT_COMPLETED';report['recognition_error_type']=type(e).__name__
    dump(out/'Google-audio-demo-QA.json',report)
    print('DEMO SUMMARY',json.dumps({k:report[k] for k in ('status','recognition','duration_seconds','clock')},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
