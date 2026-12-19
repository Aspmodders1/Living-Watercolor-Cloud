# Living Watercolor V4 — Character Engine
A separately versioned original procedural watercolor character library and performer. V3 source and approved voice recordings remain unchanged. This is **not** a text-to-video model or a 3D human animator.

## Mobile operation (no local rendering)
In GitHub → Actions → **Living Watercolor V4 Character Engine** → Run workflow:
- **demo**: renders five shots, nine independently designed characters and ten real Hindi dialogue cues. Download the MP4, reference sheets and QA from the artifact.
- **character-preview**: enter a name, age group and integer seed (0–2147483647). Optionally choose the build, face shape, hair, garment and fabric pattern (or Auto). The deterministic generator creates an original editable JSON profile and rendered character reference sheet. The same name, age, seed and design overrides reproduce the exact profile. No model or API download.

The demo reuses ten existing original public WAVs and their actual V3 acoustic phoneme tracks. No source PCM, text or timestamps are changed. Character/scene identifiers are explicitly recast for the rig audition, so voices are intentionally reused and are not custom age-matched casting. Fresh voices can be aligned via the existing Hindi phoneme tool. The alignment cache provenance and exact SHA-256 are recorded and validated.

## Profile schema & identity
A catalog may contain 1–128 profiles. There are 4 age groups (child, teen, adult, elder), 4 body builds, 6 face outlines, 9 hairstyles, 4 eye designs, 4 noses, 4 eyebrow types, 4 facial-hair options, 8 garment silhouettes, 5 fabric patterns, 3 neckwear options, skin/hair/iris palettes and six accessory types. Age changes stature, head/torso/leg proportions; build changes breadth. Every actor has a persistent ID, deterministic seed and hashed identity; per-scene wardrobe can change without modifying face or hair. The compiler validates IDs, colors, assets and options. The demo includes 8 distinct garment types across nine profiles plus a second outfit for Meera. An arbitrary number of combinations is not a promise that every design is aesthetically good; review custom previews.

The retarget rig uses the existing V3 exact ground target for each ankle and solves age-scaled two-link legs, shoulder/elbow/wrist shapes, jaw morphs, eyelids, gaze and emotion. A 120 Hz geometry audit checks reach, planted contact and bone lengths; render uses two shutter samples at 30 FPS. Mouth shapes use unchanged acoustic intervals and speaker isolation; faces support forward-facing, gently tilted and mirrored posing, not free 3D rotations.

## Local
```sh
python -m unittest discover -s character-engine -p test_character.py -v
python character-engine/render_cast.py --out character-output
python verify.py character-output/character-engine-demo.mp4 --report character-output/video-QA.json
python character-engine/catalog.py --id custom --name Asha --seed 2026 --age adult --out custom.json
python character-engine/render_cast.py --sheet-only --catalog custom.json --out custom-preview
```
Edit demo-catalog.json / demo-story.json or supply your own paths using --catalog, --story and --alignment. Profiles and named outfits are reusable across shots. The story compiler uses V2 shot validation; a demo is capped at 60 authored seconds. New voice tracks require matching acoustic alignment from lip-sync/align.py; do not relabel arbitrary audio. The demo is a technical original-character audition, not a new plot. All assets committed here are original project-generated content; do not add private voices or scripts to the public repository.
