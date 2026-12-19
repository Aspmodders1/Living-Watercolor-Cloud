# Living Watercolor V2 — structured story engine

V1 remains unchanged. V2 is a reusable CPU-based 2D story renderer that turns a bounded, authored JSON storyboard into an MP4. It uses original procedural watercolor illustrations, a stable two-style character skeleton, actor palettes, articulated walk/run cycles, gestures, blinking and emotion shapes, animated props, weather, camera zoom, four setting templates and multi-scene editing. The included 60-second story "खोई हुई लालटेन" has six scenes and 11 Hindi dialogue cues. The story and art are newly authored.

The GitHub workflow **Living Watercolor V2 Story** automatically runs when V2 files change; alternatively use Actions → Living Watercolor V2 Story → Run workflow. Download the artifact (MP4 with Hindi subtitle track, SRT, compiled storyboard and two QA reports). The standard runner is CPU-only. Artifacts retain for three days. Keep the public repo free of private scripts and personal voice assets.

### Story input
Edit v2/story.json. Define character palettes, hairstyle, voice variant, pitch and speed; scenes in sequence with duration (3–20 seconds; ≤60 seconds total), location, mood, weather, camera focus and zoom; cast with positions (x, floor, scale), motion, expression and optional arrival time/facing. Dialogue is per actor with relative start and max duration, nonoverlapping. The compiler calculates absolute cue timings and validates all inputs. The renderer does not automatically invent a character's artwork or infer a complete storyboard from arbitrary prose: the assistant or human authors the structured scene instructions. Two hairstyles, four environment templates, one lantern prop and seven emotion labels are provided.

Hindi dialogue uses offline eSpeak NG Hindi with per-character pitch and variants. It's synthetic and not a professional human voice. The mouth shape responds to the actual audio envelope rather than phoneme-level lip sync. Cues that exceed their windows are sped up, using FFmpeg. SRT and selectable Hindi MP4 captions are included. Ambient wind/rain and a small original synthesized score are mixed under dialogue. No API key.

### Local commands
Install Python dependencies, FFmpeg and espeak-ng. Then run from repository root:
```
python -m unittest discover -s v2 -p test_story.py -v
python v2/story_render.py --story v2/story.json --output output-v2
python verify.py output-v2/lost-lantern.mp4 --report output-v2/QA.json
python v2/check_story_output.py output-v2
```
`--preview` omits intelligible speech and is solely for visual smoke testing. `--still 26` samples a single frame. Do not present debug preview audio as actual Hindi dialogue.
