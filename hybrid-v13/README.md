# V13 — continuous living-watercolor motion and expressive Hindi dialogue
V12 user feedback: walking appeared stop/start and jump-cut, speaking expression was unclear, clicking/tapping was audible around dialogue, and picking up/drinking/setting the cup was discontinuous. This development version preserves original character paintings, Part 1, V12, and the main branch. No Part 2 has been produced.

## Changes
- Front and rear: periodic spline landmark inbetweens, geometry-matched premultiplied paint, one signed-distance silhouette, fixed source canvas. Side: fully continuous four-limb painted strips with two-bone ankle/knee rig, explicit stance and swing trajectories, heel/toe pivot, counter-swinging arms, shoulder and hem follow-through. Continuous root travel and camera follow at 30 fps, instead of moving root only on pose changes. Small overlaps can still deform cloth/foot shapes.
- Cup: original single cup/table isolated. Table and body stay anchored; one existing painted arm is rigged through reach, grasp, lift, hold, tilt at mouth, lower, contact, release. Cup position is constrained to the wrist while held, and the same cup rests on the table before/after. No extra cup or teleport across ownership; no explicit water simulation. Dedicated right-facing shot, not universal arbitrary-object manipulation.
- Dialogue: registered painted worried eyes/brows, a timed blink in the real pause, concerned/question acting and subtle head motion, geometry-aware mouth-shape transition and a more restrained teeth vowel; the 21 IPA classes still use eight painted lip groups. The provided 1.94 s Hindi recording and exact sample alignment are preserved. New mouth and upper-face animation run independently.
- Voice restoration: attenuate short high-band peaks, silence machine-identified quiet intervals with smooth boundary fades; no added music, knocks, impacts or rhythmic foley during the dialogue. No time-stretch, no new voice, no API call. Original human-perception score cannot be established by waveform correlation alone.
- Existing pair, finger and emotion demonstrations reused; their known topology-changing match cuts remain. No attempt to claim studio-grade animation or independent human audio sign-off.

## Run
```sh
python -m pip install Pillow numpy scipy
cd hybrid-v13
python test_v13.py
python render_v13.py --out output
python validate_v13.py output
python plan_v13.py example-plan.json --out output/custom-plan
```
V12 assets and V11 side artwork are reused; V13 is separate. The reusable JSON sequence renderer accepts authored shot intervals and bounded retiming, plus an external verified 24 kHz mono PCM16 WAV and existing V12 acoustic-alignment JSON pair for dialogue. The concerned expression is authored for the demo question, not automatic semantic acting for every script. Existing mobile panel/general story renderer remain unchanged; select V13 renderer explicitly. No external AI service required for cached assets.
