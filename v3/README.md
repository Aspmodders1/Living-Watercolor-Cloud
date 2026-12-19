# Living Watercolor V3 — full performed story
A reusable CPU storyboard renderer for original watercolor animation. The current demo is the complete six-scene Hindi story **खोई हुई लालटेन**. Existing original characters and 11 existing neural voice clips are preserved: six previously auditioned Veena Kavya female takes and five Svara male takes, not new voice synthesis or private recordings. The full audio files are hashed before alignment and again before rendering.

Use Actions → **Living Watercolor V3 Full Performance** → Run workflow. Select 360 / 540 / 720 portrait width and 24 / 30 fps. Download the actual movie and reports in the artifact. The public workflow is CPU-only, bounded to 90 seconds of final runtime, and requires no paid API key. Standard GitHub Actions policies apply. Source and demo dialogue are public; do not upload private voice references or private scripts to a public repository.

## Performance system
- CTC acoustic phone alignment of every WAV against exact script, on a 24 kHz sample clock. Script disagreement and posterior warning flags retained; no claim of human-verified boundary accuracy.
- 19 phoneme visemes plus rest, independent jaw/chin deformation, blink, gaze, eyebrows, cheek shapes, emotion ramps and tear streaks. Mouth movement is independent of listening reactions.
- World-space alternating stance and swing feet, fixed-length two-link knees and elbows, reach clamping, hip weight shift, gestures with anticipation and follow-through, secondary hair/scarf motion and breath. Body geometry checked at 120 Hz; two temporal shutter samples per delivered frame. This is not optical flow, neural animation, or verified 1.1 ms motion accuracy.
- Authored semantic gesture and expression overrides in blocking.json. Voice energy changes gesture magnitude, not mouth timing. Expression presets include sadness, joy, worry, focus, wonder, cry, anger and calm. Not an arbitrary prose-to-video generator.
- Speaker-biased camera, watercolor/charcoal/wind transitions during shot leads, stable paper texture, rain, lantern and fireflies. Original low-level tones, wind/rain and footfall effects, 8 dB dialogue duck and headroom protection. A measured static-gain/short look-ahead peak limiter masters delivery to approximately -16 to -14 LUFS without resynthesis; all cue clocks are rechecked. Selectable Hindi subtitles.
- Schedules exact audio without cutting or speeding it up; story scene may extend to accommodate a longer line. Original storyboard validation remains in V2.
- Motion/voice diagnostics are tests of geometry, sample clocks and file integrity, not subjective naturalness. Review any flagged phone boundaries manually and listen/watch the output. No photorealistic 3D, precise physics of liquid pigment, or automatic arbitrary scenery/character generation.

## Local invocation
```sh
python -m unittest discover -s v3 -p test_performance.py -v
python lip-sync/align.py --demo v3/voices.json --out performance-output
python v3/pipeline.py --alignment performance-output/phonemes.json --out performance-output --width 540 --fps 30 --samples 2
python v3/master.py --out performance-output
python verify.py performance-output/living-watercolor-v3.mp4 --report performance-output/video-QA.json
```
For another Hindi storyboard, author compatible scene data and an exact ordered WAV manifest, run acoustic alignment and update semantic blocking. V1/V2 and earlier lipsync workflows remain available.
