"""V16 story path uses V15 validated planner and voice pipeline, V16 compositor."""
import sys,json
from pathlib import Path
from cast_v16 import PaintedCast,old,ROOT,REPO
render=old.render_story
def render_story(plan,alignment,out,voices=None):
    old.PaintedCast=PaintedCast
    raw=render(plan,alignment,out,voices)
    path=raw.with_name('Living-Watercolor-V16-Story.mp4');raw.rename(path)
    qa=Path(out)/'QA.json';q=json.loads(qa.read_text())
    q.update(renderer='v16 painted speech + scene-aware matte',limitations=['10 reusable designs; grounded micro-motion and painted dialogue portraits, not full action or 3D rigs for every design','Four painted speech keys per new portrait, acoustically aligned with continuous weighted geometry; not individually painted every Hindi consonant','Approved original walk/cup code unchanged'])
    q.pop('limitation',None);qa.write_text(json.dumps(q,indent=2,ensure_ascii=False));return path
def main():
    old.render_story=render_story
    old.main()
if __name__=='__main__':main()
