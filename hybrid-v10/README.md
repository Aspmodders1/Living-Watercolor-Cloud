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
