"""Optional independent ASR sanity check, not an emotion or artistic-quality test."""
import argparse,json
from pathlib import Path
from quality import cer
def main():
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);a=p.parse_args()
    from faster_whisper import WhisperModel
    model=WhisperModel('base',device='cpu',compute_type='int8',cpu_threads=4,num_workers=1)
    report=json.loads((a.folder/'technical-QA.json').read_text());results=[]
    for c in report['clips']:
        segments,_=model.transcribe(str(a.folder/(c['id']+'.wav')),language='hi',beam_size=3,condition_on_previous_text=False)
        pred=' '.join(s.text.strip() for s in segments).strip()
        score=cer(c['text'],pred)
        x={'id':c['id'],'expected':c['text'],'recognized':pred,'character_error_rate':score,'requires_review':score>.18}
        print(json.dumps(x,ensure_ascii=False),flush=True);results.append(x)
    (a.folder/'pronunciation-review.json').write_text(json.dumps({'asr':'faster-whisper base (automatic; recognition errors possible)','clips':results,'mean_CER':round(sum(x['character_error_rate'] for x in results)/len(results),4),'listening_required':True},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
