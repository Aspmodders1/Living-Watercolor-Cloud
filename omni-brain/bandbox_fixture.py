"""Adapt the existing, real Band Kamra source alignment to the new plan interface.
This is a regression fixture, NOT output of an AI model."""
import argparse,json
from pathlib import Path
from brain import save
from compile import compile_plan
ROLES=['Tara','Narrator','Mother','Narrator','Father','Narrator','Mother','Narrator','Father']
SHOTS=[['hook'],['memory','photo','lonely'],['mother'],['door','listen','latch'],['doorvoice'],['relief','approach','grasp'],['warning'],['reaction'],['behind','reveal']]
EMO=['excited','emotional','kind','suspense','kind','emotional','fear','suspense','serious']
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
src=a.source
if not (src/'alignment.json').exists():src=next(src.rglob('alignment.json')).parent
cues=json.loads((src/'alignment.json').read_text())['cues'];assert len(cues)==9
plan={'title':'बंद कमरा','continuity':'तारा को चेतावनी मिली कि पास खड़ी महिला उसकी माँ नहीं है।','cues':[{'role':r,'text':c['text'],'emotion':e,'shots':s} for c,r,e,s in zip(cues,ROLES,EMO,SHOTS)]}
save(plan,a.out);m=compile_plan(plan,src,a.out/'prepared');assert len(m['shots'])==16;assert m['frames']>1400
print('REAL VOICE REGRESSION:',m['frames'],'native frames,',len(m['shots']),'shots; no new TTS requests; not model-generated script')
