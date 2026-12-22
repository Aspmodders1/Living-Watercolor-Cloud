# V20 resume – 2026-12-22

The prior read-only chat reported a V20 dissolve and foot correction, but the last
recoverable GitHub source was V19 (commit 1da3a77e59c1c1abadb58d0359fe06a8c64aa294).
This is a reconstructed continuation, not a copy of the unavailable V20 files.
The approved V18 painted renderer and the default main branch are not changed.

## Implemented
- Integer video frame and 24 kHz audio-sample edit clock for 24/30/60 fps; one
  verified Hindi dialogue cue with a 60 ms pre-roll and at least 40 ms tail.
- Bit-exact original PCM cue, 2 ms edge guards outside the cue, explicit rejection
  of too-short shots, and trace/audio clock verification before MP4 creation.
- Explicit paper transition for quiet footage only; cuts at both speech boundaries.
  The outgoing frame is held during the short fade to paper; this is a limited
  technical edit, not motion-aware cinematic compositing.
- V19 custom-plan bug fix: the parsed action name no longer shadows actor rig A.
- Reconstructed independent foot yaw and roll during stepped turns; test the
  geometry of both planted feet and actual Blender pose-bone toes.

## Reproduce
Requires Python with numpy and Pillow, Blender 4.3+, FFmpeg/FFprobe.
From the repository root:
```sh
python rig-v19/test_kinematics.py
python rig-v20-resume/test_edit_clock.py
blender -b -t 4 --python-exit-code 1 --python rig-v19/validate_blender.py -- geometry-QA.json
python rig-v20-resume/render.py --plan rig-v20-resume/qa-plan.json --out v20-audio-qa --fps 60 --audio-only
python rig-v20-resume/render.py --plan rig-v20-resume/qa-plan.json --out v20-render-qa --fps 30 --width 144 --height 256 --samples 4
```
Choose a fresh output folder for a video render. Use 270x480/8 samples or higher
for a more readable technical preview; use a different folder per test.

## Verified locally
- 8 V19 analytic tests and 6 edit clock tests passed.
- Actual Blender geometry QA passed: 47 bones, 87 skinned mesh objects,
  30,611 normalized vertices, 609 evaluated meshes, 7 poses.
- Actual 30 fps, 139-frame, 4.633-second H.264/AAC technical render decoded;
  video and audio durations differ by less than one frame.
- 46,560 source Hindi PCM samples were preserved verbatim in the timeline WAV
  (AAC is lossy). The phoneme clock matches the sample offset at all three FPS.
- 24/60 fps were validated in edit-clock and lip-clock unit tests, not in a
  full Blender video. No subjective listening or production-quality approval
  is claimed. Representative rendered frames were inspected; draft resolution
  and four Cycles samples still produce conspicuous noise.

## Next checkpoint
1. Run larger-sample/high-resolution 30 fps and 60 fps tests; inspect full
   motion, foot contacts, facial close-ups, dissolve aesthetics and audible
   boundaries. No major story renders until technical and artistic gates pass.
2. Reduce render noise, add subtle moving transition/lighting continuity,
   refine character sculpt/eyes/lip proportions, hair/clothing, hand/prop and
   embrace collision. Preserve artist-approved V18 rendering path.
3. Expand distinct character models and integrate multiple verified dialogue
   cues, sound effects and music only after the above tests.
4. No new Hindi voice generation/API usage or production film in this pass.

See QA-2026-12-22.json for the measured draft render and geometry reports.

## Newer quality continuation
See [QUALITY-2026-12-22.md](QUALITY-2026-12-22.md) and
[QA-QUALITY-2026-12-22.json](QA-QUALITY-2026-12-22.json) for the subsequent
native 60 FPS, HD motion, spatial denoising and pigment-transition work.
