# Living Watercolor Cinema — CPU renderer v1.0

An original, procedural 2D watercolor animation prototype adapted from the supplied micro-motion specification. The included short, **The Petal's Promise**, is an original 12-second portrait scene. It is a moving hand-drawn-style illustration, not a slideshow or a 3D/Roblox asset. No network calls, GPU, model download or API keys are necessary for the reference demo.

## Requirements
- Python 3.10+ with Pillow and NumPy.
- FFmpeg with the libx264, AAC, loudnorm and flite filters/encoders; FFprobe for validation.
- For input narration WAV, FFmpeg does not need flite if every cue specifies an external file.
- Tested in a Linux CPU environment. Android/Termux is not tested and its FFmpeg build may not include flite. Use the saved video directly on a phone, or provide separately generated narration WAVs if flite is unavailable.

## Run
From the extracted directory:

```sh
python -m pip install -r requirements.txt
python render.py --size 540 --samples 1 --output demo.mp4
python render.py --size 720 --samples 2 --output demo-hd.mp4
python render.py --size 540 --frame 7.7 --output still.png
python verify.py demo-hd.mp4
```

The bundled render uses 720×1280, 24 fps, 12 seconds, two temporal shutter samples, H.264 + AAC. It streams frames to FFmpeg without writing hundreds of individual PNGs.

## Customize the repeatable scene
Edit demo.json: duration (4–60 seconds), fps, seed, narration cue times and text/voice. The original character and story blocking are a fixed rig and timeline, stretched to fit the duration. This prototype does **not** transform arbitrary stories into new characters and shots automatically. To add new scenes, create another rig/background/timeline and adapt render_frame.

The animation includes continuous mathematical pose curves, breathing, blinks, gaze, hair/scarf movement, the forearm/fingers, drifting petals, a tear, a camera dolly, watercolor-paper noise, a warm-to-cool pigment bleed, and a smile-to-grief-to-calm expression. This is authored procedural animation, not dense optical flow or a neural video generation model.

The reference English narration is synthesized locally with FFmpeg's built-in flite voice. Its voice is intelligible but synthetic and not professional character dubbing. For Hindi, place a Hindi voice WAV in the same folder and replace each cue's text/voice with a file property, for example:

```json
{"at": 0.55, "file": "hindi_line01.wav"}
```

Narration is separately timed and environmental wind and original synthesized musical notes are ducked under it. The audio uses loudness normalization and fits the video duration. Narration is off-screen, not character lip-sync. No generated Hindi speech is claimed.

## Limitations
- Original procedural art is intentionally simple; this is not a reproduction of an existing film, a full AI animator, or production-quality hand-painted animation.
- The character rig, foreground, background and shot design are reusable only within this specific scene until more rigs are authored.
- No automatic speech-to-viseme alignment, full-body walk cycles, 3D projection, optical flow or 909-fps frame delivery.
- Subframe samples integrate a short shutter interval; selectable 1–4 samples per frame. They do not guarantee 1.1 ms visual accuracy.
- Local English TTS is a constrained fallback. Import external Hindi WAVs to customize language/quality; those WAVs are not included.

## GitHub Actions cloud rendering

This edition can be run on a standard Linux GitHub Actions runner, so no local phone rendering is needed. The workflow is deliberately bounded and uses read-only repository permissions. It can render the included scene at width 360/540/720, FPS 12/24/30, and 4–60 seconds. The original English narration requires at least 12 seconds; set narration to false on shorter tests. The JSON request is validated before rendering. No secrets or paid API are required.

1. Place all contents of this directory at the root of a new GitHub repository, including the hidden .github directory.
2. Open Actions → Living Watercolor Render → Run workflow. Alternatively edit and commit jobs/render-request.json to trigger a render automatically.
3. Open the workflow run. If successful, use the Artifacts download named watercolor-video-<run number>. It contains the MP4, effective configuration and QA report.
4. Artifacts expire after three days. Download them promptly.

The preset request is the full 12-second portrait demo. This is a limited renderer for one original scene, not a service that accepts arbitrary story prompts. Public repository contents (including committed narration/scene assets) are public, so do not commit private voices, scripts or credentials. Keep jobs small, respect GitHub Actions usage policies, and do not use this as an unlimited general-purpose compute farm.

Cloud workflow is prepared; GitHub execution must be verified once a repository exists. The local CPU render has been tested.

## V2 story renderer
See [v2/README.md](v2/README.md) for the separate structured multi-scene story renderer and Hindi dialogue workflow. V1 remains available.

## V4 character engine

See [character-engine/README.md](character-engine/README.md) for age/build/face/hair/wardrobe catalogs, seeded original characters and the CPU cloud character audition. The V3 renderer remains available.
