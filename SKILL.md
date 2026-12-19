---
name: living-watercolor-cinema
version: 1.0.0
description: Render and validate an original procedural watercolor 2D portrait animation with a CPU-only renderer, timed narration and ambient audio.
---
# Living Watercolor Cinema

## Execution instructions
1. Check that Python, NumPy, Pillow, FFmpeg (libx264/AAC/loudnorm; flite for included TTS), and FFprobe are installed.
2. Inspect demo.json; never claim a voice language not actually provided. For Hindi or character voice recordings, use imported WAV cues.
3. Use render.py with the scene configuration and width; use 540 for draft, 720 for reference output. Render with 2 shutter samples by default for improved motion sampling.
4. Check representative frames at 2, 5.5, 7.7, and 11 seconds; verify silhouette, expression shifts, tears, moving cloth and petals, color-transition continuity.
5. Run verify.py on final MP4. Verify stream duration, codecs, frame count, resolution, frame differences, audio presence and decode integrity. Listen for narration intelligibility where playback is available; do not claim subjective audio approval if untested.
6. Deliver the actual rendered MP4 and disclose any failures or important prototype constraints.

## Creative direction
Use original character designs, warm charcoal line art, textured paper, loose brush washes, and emotional expression cues instead of vector-clean outlines or 3D/plastic styles. Preserve identity across frames. Use negative space, anchored grain and readable motion. The fixed reference scene changes from wonder/smile to grief and a calm hold. Avoid copying specific characters, scenes or artwork from an existing animation.

## Scope
This is an executable procedural scene renderer, not an arbitrary-script generative video engine. Separate character/shot rigs are required for new stories. It supports interpolated continuous pose functions and optional temporal sampling, not validated 0.0011 s motion accuracy. It provides an offline English narrator fallback or user-supplied WAV narration and an original procedural soundtrack, not automatic multilingual professional dubbing or phoneme lip-sync.
