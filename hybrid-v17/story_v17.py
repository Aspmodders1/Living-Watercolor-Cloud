"""Preserve the accepted renderer/voices; replace only V16 face path."""
import json
from pathlib import Path
from cast_v17 import PaintedCast,old,ROOT,REPO
render=old.render_story
def render_story(plan,alignment,out,voices=None):
    old.PaintedCast=PaintedCast
    raw=render(plan,alignment,out,voices)
    path=raw.with_name('Living-Watercolor-V17-Whole-Face-Dialogue.mp4');raw.rename(path)
    qa=Path(out)/'QA.json';q=json.loads(qa.read_text())
    q.update(renderer='V17 whole-painting facial geometry',limitations=['Same 10 painted designs and checked Hindi phoneme clock; four whole portrait keys per design, not a neural or 3D face model','Articulated neck/head, brow and subtle eyelid motion; not independently painted every expression','Existing V15 cup and walk unchanged'])
    q.pop('limitation',None);qa.write_text(json.dumps(q,indent=2,ensure_ascii=False));return path
def main():
    old.render_story=render_story
    old.main()
if __name__=='__main__':main()
