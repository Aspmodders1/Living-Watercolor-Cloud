# Hybrid Watercolor V10 — visual proof of concept

An isolated motion test for Living Watercolor Cinema. The original raster character art (RGBA) and courtyard background are included. The procedural runtime deforms the actual painted pixels with inverse texture meshes, instead of drawing geometric cartoon shapes. Rendering needs Python, Pillow, NumPy and FFmpeg, CPU only; no TTS API, video generation service, or GPU is called.

## Run
```sh
python -m pip install Pillow numpy
python render_motion_test.py --out output
```
Output: 10-second, H.264/AAC, 720x1280, 30 FPS MP4 (plus a technical rig description and temporary score WAV).

## What works
- Constant painted character identity and separate painted environment.
- Localized eyelid, brow, smile and head motion.
- Subtle breathing, arm swing, braid and cloth sway with planted feet.
- Three cinematic framing cuts and slight camera push-ins, independent shadow, parallax and sunlit particles.
- Original synthesized gentle instrumental score.

## Scope and next work
This specific proof of concept uses a single fixed pose and manually calibrated landmarks. It does NOT yet support walking/crossed arms/turning, full facial viseme art, multi-character interaction, changed clothing or general screenplay input. The visual test has no spoken dialog. For V10 production, add consistent turnaround/pose sheets, independently articulated limbs and facial mouth/eyelid assets, then connect the existing V9 Google voice and phoneme alignment. Keep V9 and Priya-Payal Part 1 unmodified. Do not render Part 2 until expressly requested.

## Articulated motion prototype (December 21)
The new `articulated_rig.py` separates original RGBA character art into a continuous triangular texture skin, with independently solved hip/knee/ankle and shoulder/elbow/wrist chains. A 15-second 720×1280/30fps H.264 test demonstrates walk, run, sit/stand, wave and subtle face deformation. The time-based pose generator uses stance/swing, foot placement in stage coordinates, contact constraints, a brief airborne running phase, and seated foreshortening. It preserves painted pixels rather than replacing the character with a vector mannequin. The same high-resolution painted source is provided as PNG in the asset package and quality-96 WebP in Git for practical repository storage.

```sh
python -m pip install Pillow numpy
python test_articulated_rig.py
python articulated_rig.py --out output
```

The dedicated GitHub Actions workflow builds and tests the motion demo without voice keys or paid video-generation services. The source character outfit is an original kurta-and-salwar test design; it is not a replacement for the established series cast. This remains a frontal 2-D prototype: true side/back turnarounds, natural 3-D depth cues, feet/toe rolling, hand/finger shape changes, stronger expressive mouth artwork, phoneme-level dialogue retargeting, and two-person interaction are outstanding. Not a production-quality gate for a story release. V9, Part 1 and Part 2 remain untouched.

### Facial expression controls
`expression_rig.py` adds a reusable calibrated face deformation model: neutral, happiness, concern, sadness, anger, and alertness, with interpolated brow/lip/cheek controls, gaze and eyelid closure. Run `python test_expression_rig.py` and `python render_expression_test.py --out output` for a separate 7-second silent close-up QA. These are closed-lip expressions, not phoneme visemes. Do not use the prototype for a final talking-character scene until pose-specific mouth interiors, tongue/teeth artwork, and Hindi audio retargeting have been tested.
