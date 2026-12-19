#!/usr/bin/env python3
"""Lightweight final delivery mastering, without resynthesis or rerendering video."""
import argparse,json,re,math,sys
from pathlib import Path
from pipeline import ROOT,compile_story,read_json,schedule,Director,mix_audio,verify_clock,invoke,dump,RATE

def measure(path):
    r=invoke(['ffmpeg','-hide_banner','-i',path,'-vn','-af','ebur128=peak=true','-f','null','-'])
    info=r.stderr.decode(errors='replace').rsplit('Summary:',1)[-1]
    def val(pattern):
        m=re.search(pattern,info)
        if not m:raise ValueError('Cannot read measured loudness')
        return float(m.group(1))
    return {'integrated_lufs':val(r'I:\s*(-?[\d.]+) LUFS'),'loudness_range_lu':val(r'LRA:\s*([\d.]+) LU'),
            'true_peak_dbfs':val(r'Peak:\s*(-?[\d.]+) dBFS')}

def master(out,story=ROOT/'v2/story.json',alignment=None):
    out=Path(out);original=out/'living-watercolor-v3.mp4';temp=out/'master-temp.mp4'
    qa=read_json(out/'performance-QA.json');cfg=compile_story(story);cfg['fps']=qa['fps']
    alignment=read_json(alignment or out/'phonemes.json');blocking=read_json(ROOT/'v3/blocking.json')
    rows,n=schedule(cfg,alignment,blocking)
    directors=[Director(sc,sc['rows'],cfg['characters'],cfg['seed']+i,blocking['scenes'].get(sc['id'])) for i,sc in enumerate(cfg['scenes'])]
    _,mixqa=mix_audio(cfg,rows,n,directors,out);before=measure(out/'mix.wav')
    gain=max(-8.,min(8.,-15.7-before['integrated_lufs']))
    # Static gain and short latency-compensated peak protection preserve voice acting.
    for attempt in range(3):
        invoke(['ffmpeg','-y','-loglevel','error','-i',original,'-i',out/'mix.wav','-map','0:v:0','-map','1:a:0','-map','0:s:0',
                '-c:v','copy','-c:s','copy','-af',f'volume={gain:.3f}dB,alimiter=limit=0.80:attack=5:release=80:level=false:latency=true',
                '-ar',str(RATE),'-c:a','aac','-b:a','160k','-movflags','+faststart',temp])
        after=measure(temp)
        result=verify_clock(temp,rows,n,cfg['fps'],out)
        if -16.1<=after['integrated_lufs']<=-14.0 and after['true_peak_dbfs']<=-.8:break
        gain=max(-8.,min(8.,gain+(-15.2-after['integrated_lufs'])))
    passed=(-16.1<=after['integrated_lufs']<=-14 and after['true_peak_dbfs']<=-.8 and all(abs(r['lag_samples'])<=RATE//cfg['fps'] and r['correlation']>=.93 for r in result))
    report={'status':'PASS' if passed else 'REVIEW','before':before,'after':after,'gain_db':round(gain,3),'attempts':attempt+1,
            'audio_clock':result,'source_audio_resynthesis':False,'video_stream_reencoded':False,'limiter':'short look-ahead / latency compensation'}
    dump(out/'master-QA.json',report)
    if not passed:
        temp.unlink(missing_ok=True);(out/'mix.wav').unlink(missing_ok=True)
        raise RuntimeError('Delivery audio did not pass loudness or clock gate; original retained')
    temp.replace(original);(out/'mix.wav').unlink(missing_ok=True)
    qa['audio_clock']=result;qa['mastering']=report;dump(out/'performance-QA.json',qa)
    print(json.dumps(report,indent=2),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--story',type=Path,default=ROOT/'v2/story.json');p.add_argument('--alignment',type=Path);a=p.parse_args();master(a.out,a.story,a.alignment)
