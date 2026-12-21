# V18 — cinematic performance (reference-informed, original watercolor art)

V18 is a CPU-based 2D whole-painted character renderer. It improves acting,
editorial rhythm, scene grading and sound without copying reference assets.
It is not a 3D character engine. V17 is available unchanged as a fallback.

## Run

From the repository root: `python hybrid-v18/story_v18.py --demo --out v18-output`.
This uses the existing cached, verified Hindi voice; no new TTS call.
Run `python hybrid-v18/test_v18.py` for seven regression tests.
Dependencies: Pillow, NumPy, SciPy, FFmpeg, Noto Sans Devanagari.

For GitHub Actions, select the hybrid-v10-development branch and the existing
story workflow (V18 Cinematic Story); choose renderer v18 (default) or v17.
Story and plan-only retain the V17 planner and credential configuration;
new speech uses the existing Google voice provider with its documented limits.
Use demo mode for no new API usage. Output location is unchanged for callers.

## Implemented
- Whole-face premultiplied remapping: jaw/cheeks, lip corners, brow, eyelids,
  subtle gaze and head rotation; expression independent of phoneme shape.
- Speaker, listener reaction and establishing coverage; target 1.75–2.1 s
  shot cadence, adjusted to utterance and scene boundaries; preserve approved
  cup and walk sequences without interrupting action.
- Subpixel push/drift, dark background separation, selective warm/cool grade
  and vignette; painted contact lighting, not a physical 3D light simulation.
- Original stereo score responds to emotion, fades and ducks under speech.
  Speech audio and phoneme track share an exact sample clock. Cue-level text
  with reading-length subdivisions; no claim of word-exact alignment.
- 540x960 native to 720x1280 delivery, 30 fps, H.264/AAC; full decode validation.

## Limits and next steps
Natural 3D-grade body turns, skin/cloth deformation, articulated fingers,
physical gaze/occlusion, prop IK, and lighting require new original multi-view
art or a genuine 3D rig. Existing legacy walk/cup animations are retained; not
all cast designs support all actions. This is not a promise of arbitrary
story-to-video or reference-equivalent animation. V18's local tests and short
cached-voice renders are proof of execution, not a subjective quality score.
