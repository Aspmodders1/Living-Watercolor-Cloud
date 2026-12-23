"""Connect the new planner to the existing screened Hindi TTS/acoustic aligner.
Explicit request cap required. No calls by default; no provider changes."""
import argparse,json,os,sys
from pathlib import Path
from brain import validate,voice_spec
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--max-new',type=int,default=0);a=p.parse_args()
 if not 0<=a.max_new<=12:raise SystemExit('Max new 0–12')
 if a.max_new and os.environ.get('LWC_FREE_VOICE_CONFIRMED')!='1':raise SystemExit('New calls disabled until existing voice free quota is confirmed')
 sys.path.insert(0,str(ROOT/'production-v9'))
 from google_provider import generate_alignment
 raw=voice_spec(validate(json.loads(a.plan.read_text())))
 source=json.loads((ROOT/'character-engine/demo-alignment.json').read_text())
 a.out.mkdir(parents=True,exist_ok=True)
 alignment=generate_alignment(raw,a.out/'voices',source,max_new=a.max_new)
 (a.out/'alignment.json').write_text(json.dumps(alignment,ensure_ascii=False,indent=2))
 print('Actual screened voice and acoustic alignment acquired')
if __name__=='__main__':main()
