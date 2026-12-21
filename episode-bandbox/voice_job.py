"""Acquire actual screened emotional Hindi PCM, using configured Gemini secret."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'hybrid-v15'),str(ROOT/'production-v9')]
import story_cast as st
from google_provider import generate_alignment,EMOTION
# Preserve the accepted voice provider and master. Intelligible, energetic short-film delivery.
EMOTION['excited']='Young girl, genuinely startled and excited, urgent natural Hindi, brisk pace, very short punctuation pauses, do not add words.'
EMOTION['emotional']='Intimate emotional Indian storyteller. Naturally brisk conversational Hindi, warm but concise, no drawn-out vowels, only short pauses.'
EMOTION['suspense']='Close intimate Hindi suspense narration, alert and brisk, clear words, short pauses, not slow or exaggerated.'
EMOTION['fear']='A frightened protective mother, urgent and human, brisk clearly articulated Hindi, no extra words.'
EMOTION['serious']='A familiar low male voice, restrained urgent warning, natural Hindi with brief pauses, not robotic.'
plan=st.load_plan(ROOT/'episode-bandbox/plan.json')
raw=st.voice_spec(plan);raw['google_cast']={'__narrator__':'Charon','tara':'Leda','maa':'Kore','papa':'Puck'}
out=ROOT/'bandbox-voice-output';out.mkdir(exist_ok=True)
(out/'cast.json').write_text(json.dumps(raw['google_cast'],ensure_ascii=False,indent=2))
source=json.loads((ROOT/'character-engine/demo-alignment.json').read_text())
a=generate_alignment(raw,out/'voices',source,max_new=12)
(out/'alignment.json').write_text(json.dumps(a,ensure_ascii=False,indent=2))
print('All voice and acoustic alignment complete',flush=True)
