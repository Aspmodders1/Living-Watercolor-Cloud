# V12 — original painted interaction and speech QA
Development-only branch upgrade; V11, main and story Part 1 are unchanged. No Part 2 was made. This is an independently executable QA stage, not yet a replacement for the general production story renderer.

## Delivered testable capabilities
- 32 newly painted key images across six transparent atlases: front/rear gait (8), interaction (4), cup actions (4), finger poses (4), expressions (4), lip shapes (8). Existing side walk from V11 uses eight intact painted keys with stance calibration.
- Two-character approach, clasp, hug and release; authored hand/clasp inbetweens. The actual embrace is an intact painted silhouette to avoid impossible arm overlap.
- Clay cup reach, hold, sip, return. Held-to-sip geometry is interpolated. Object ownership is tracked; table and cup are painted into each key, not independently reusable 3D objects.
- Animated finger curl, grip and release using matched landmarks. Small delayed hair and cloth mesh follow-through, and emotion-specific jaw/shoulder micro-motion.
- Hindi sample-accurate 24 kHz dialogue from the existing V9 QA recording, checked against its original SHA-256. Uses the cached forced acoustic alignment. 21 phoneme classes map to eight hand-painted lip shapes, localized to the mouth, with bounded transition coarticulation and pause/bilabial closure. Alignment is machine-estimated, not independently human-verified.
- Front, side and rear walking, perspective and stable ground-plane staging; shadow from flattened silhouette plus contact shadow, warm light, depth blur, camera motion, match cuts and a brief dip transition.
- Original low-volume synthesized bed and foley, ducked under dialogue.
- Actual 720×1280 30 FPS H.264/AAC output (~21 seconds). Trace JSON records each frame's states, contact ownership, camera, speech and lighting. Unit tests, frame count, decode and waveform correlation validate pipeline.

## Run
```sh
python -m pip install Pillow numpy scipy
cd hybrid-v12
python test_v12.py
python render_v12.py --out output
python validate_render.py output
```
Existing dependencies: `../hybrid-v11`, `../hybrid-v10/assets/courtyard.webp`, `../lip-sync/visemes.py`. No live TTS API or new paid key needed for cached QA.

## Known limits and next work
This is painted-key animation, not arbitrary character interaction or a physics-based 3D rig. Hug/release and cup pickup/placement use match cuts for changing topology, rather than fully continuous cloth/arm collision simulation. The intermediate painted geometry may still have small shape shifts. Motion and finger flexibility are limited to the authored set. Full 360° turning, arbitrary props, collision/IK, continuous dialogue emotion blending, and 1080p mobile panel/general story integration require their own implementation and QA. No percentage of artistic perfection or video virality is claimed.

## Reuse the library in another shot sequence
```sh
python plan_renderer.py example-plan.json --out custom
```
The JSON plan selects/reorders the eight authored shot types, trims and bounds retiming, and exports a separate playable MP4 and frame trace. A speech entry can include `"wav": "relative/path.wav"` and `"alignment": "relative/path.json"` to drive the same new face from another 24 kHz mono PCM16 recording and the existing sample-clock alignment JSON schema (the SHA-256 must match). Speech is never retimed. For a novel script, generate the real audio and acoustic alignment with the existing V9 voice/lip pipeline first. The plan renderer is a standalone reusable module; mobile panel and general story renderer remain unchanged.
