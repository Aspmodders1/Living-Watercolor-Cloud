# Living Watercolor V15: reusable painted cast and one-click Hindi story job

Includes ten new original full-body 3/4 view paintings: young woman, young man, girl, boy, mother, father, grandmother, grandfather, female doctor, male doctor; plus the original V14 heroine. Four new background paintings plus prior courtyard. Files are isolated RGBA WebP, with fixed design IDs, physical height ratios and calibrated mouth anchors. No external art downloaded.

The V15 cup patch changes only the wrist/forearm direction and rounded elbow transport: from ~90 degrees wrist bend to ~29 degrees at the sip endpoint. The approved V14 walking and V13 face/voice stay unchanged. Run `showcase.py` to see cup motion at 60 fps followed by the ten newly painted cast members at 30 fps held in a 60 fps MP4. This reel is intentionally silent.

## Mobile: prompt to story video

Open GitHub Actions → **V15 Painted Cast Story** → Run workflow. Select branch `hybrid-v10-development`. Use mode **story**, paste a short Hindi story prompt, choose max new voice requests (0–12, default 8). It uses the previously configured repository Actions secret `GEMINI_API_KEY`, never exposed to the browser or committed. One Gemini Flash text planning request and bounded V9 TTS/recognition/acoustic alignment. No retry with paid model. If API unavailable, quota exhausted, voice rejected or plan invalid, workflow stops with a reviewable failure. External provider billing/free quota depends on the account; this engine cannot guarantee zero cost. Only start story mode when your Google project has the desired free-tier/billing limits. Demo mode requests no external API.

The planner selects fixed cast designs, places, speech/emotion, narrator, pacing, and shot types. Repeated names keep the same design ID. Five supported places: home, village, clinic, school, courtyard. Narrator stays offscreen and character speech maps to acoustic Hindi phone intervals. Existing verified Hindi phoneme alignment and named Google voices reused. 12 speech cues/8 scenes per job, max 3 on screen, 8 speaking roles (individual gender voice capacity is enforced). Short stories only; split longer stories into parts. The workflow is public; avoid confidential scripts in workflow inputs/artifacts.

**Scope:** The 10 new designs have reusable *starter* micro-motion, not yet individually authored 360° poses, natural walks, hugs, or complex hand interactions. The original heroine retains the V14 side walk and V15 cup motion, supported in courtyard wide shots with narrator. Unsupported physical action is handled by narration/reaction blocking rather than pretending that it is animated. New painted faces map phones to simple mouth shapes (not the individually authored V13 facial rig). An actual free-key story-mode run is required to validate current Google quota/model availability. It does not guarantee the artistic quality of arbitrary stories.

## Local or cloud execution

```sh
python test_v15.py
python story_cast.py --demo --out v15-demo
python showcase.py --out v15-cast
# use a manually validated screenplay instead of AI planning:
python story_cast.py --plan example-plan.json --out output --plan-only
# story render with screened voices uses existing production-v9 dependencies
python story_cast.py --prompt-env --out output --max-new 8
```

Demo uses previous approved exact recording and acoustic file (no new speech requests). GitHub artifacts include MP4, plan and QA. Main, prior releases and Priya/Payal Part 2 untouched.
