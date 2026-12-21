# V17 Whole-Face Dialogue

V16 lower-face patch compositing is removed for all ten new painted cast designs.
Every source is a complete painted head-and-shoulder pose. Optical-flow
registration aligns the entire artwork; measured lip apertures guide continuous
coordinate deformation. The renderer blends premultiplied complete artworks
on shared geometry, not cropped mouth images. Head and neck pivot separately
from shoulders; expression-responsive brow motion and subtle eyelid narrowing
are part of the same rig. No runtime generation or additional API requests.

The existing V16 mattes, lighting, scene positioning, narrator and story schema
are retained. Original V15 cup and walk actions stay delegated unchanged.
The same existing GitHub Actions workflow path dispatches V17 for new story jobs.

## QA
```bash
python hybrid-v17/test_v17.py
python hybrid-v17/story_v17.py --demo --out v17-output/story
```

The cached Hindi line “कौन है? इतनी रात को?” renders 72 frames at 30 fps,
with the existing WAV and sample-level phoneme clock. Tests check full paintings,
nonmouth movement, alpha change, distinct visemes, mouth closure, eye-shear
guard, audio digest, and pixel-exact original cup regression. Ten face asset sets
were checked in pose previews; real audio dialogue was rendered for Meera only.
The original supported micro-motion and action limitations remain. This is
a 2D painted morph rig, not a neural talking-head or complete 3D facial scan.
Eyelids use subtle geometric narrowing, not a separately painted full blink.
