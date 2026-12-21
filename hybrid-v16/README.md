# Living Watercolor V16 — compositing and speech repair
The original V15-approved cup and walk renderer is delegated unchanged. The V16
story workflow retains the existing workflow filename and dispatch inputs, but
now uses hybrid-v16/story_v16.py for demo and prompt-based rendering.

## Repair
- 10 original full-body artworks: background holes remain transparent, partial
  edge pixels are decontaminated before premultiplied scaling. Ground/contact
  shadows and scene-aware color cast replace flat sticker compositing.
- 10 same-design full painted head-and-shoulder artwork sets, four painted
  viseme keys each (rest, open AA, rounded OO, spread/teeth EE). Mouth
  landmarks are registered and continuously deformed to target phone
  geometry; the real painted mouth texture replaces the V15 procedural ellipse.
  Upper face and portrait silhouette stay stable. Dedicated dialogue shots
  use complete portrait artwork, never a replacement head placed on a body.
- The acoustic V15 Hindi sample clock, distinct voices, narrator handoffs,
  validated story planner, and V15 cup/walk code are retained.
- Scene lighting, small camera drift and grounded continuous breathing sway
  work for all ten designs. Original artwork packs are unpacked locally by
  the runner (no internet fetching or image-generation API required).

## Run
```bash
python hybrid-v16/test_v16.py
python hybrid-v16/story_v16.py --demo --out v16-output/story
python hybrid-v16/showcase.py --out v16-output/showcase
```
In GitHub Actions choose **V16 Painted Cast Story**, select `story`, and
provide a Hindi story prompt; the existing Gemini secret is required only
for planning/new voice. The demo uses an existing aligned WAV and no API calls.
The cast showcase is silent for the first five pairs, then plays the existing
recording “कौन है? इतनी रात को?” with the new mouth rig.

## Limits
This version targets cutout and fake-mouth artifacts, not full animation of
arbitrary actions. The close-up and full-body assets are separately painted
same-design views; small likeness differences may occur. Four painted keys
are continuously shaped by phone parameters, not a separate painting per
Hindi consonant. Ten cast members support idle/listen/talk/reaction
micro-motion; arbitrary object manipulation and walking remain limited to
the existing original character rig. A successful cached demo does not prove
all future story prompts or Google TTS requests will succeed.
