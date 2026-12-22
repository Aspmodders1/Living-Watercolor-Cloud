# V22 original character and cinematic performance (2026-12-22)

Opt-in with `--cinema-v22` in the native renderer or V20 editor. This enables V21 art and adds the V22 original character profile; default V19/V20 and opt-in V21 remain available. V18 artwork is unmodified. No API call or new voice asset is required.

* Unified rest-space profile for 77 head meshes and all head shape keys; 12% shorter head height with gentler lower cheek width, a lower head placement, tapered neck and less bulky upper sleeve. Original skeleton, weights, hand/foot IK and poses remain unchanged.
* Conformal iris/pupil patches on the actual ellipsoidal sclera (not protruding balls), smaller pupils and a narrower lid aperture; separate inner-brow and asymmetry controls, held eye fixations and a smooth refixation. Eyelid closure is geometric, with curved-skin clearance corrected after finding a visible white sliver in the first motion candidate; the revised full-blink still hides pupil and sclera. This is not a pasted face. Blinks during Hindi dialogue use verified REST intervals from the exact existing alignment. This does not change jaw, round, wide or press controls.
* Closer skin, lip and tooth tones, less plastic glare, softer shadow palette, original spatial background/plaster and dusk window shader. Dialogue/reaction cameras use restrained continuous push and appropriate focus, rather than jumpy edits.
* Original character still looks stylized; anatomy, cloth physics and a richly hand-painted appearance require further work. Low-sample video is for engineering QA, not final release quality.

Verification: `python rig-v19/test_cinema_v22.py`, `blender -b -t 4 --python-exit-code 1 --python rig-v19/validate_blender.py -- /tmp/v22-geometry.json --cinema-v22` and

```sh
python rig-v20-resume/render.py --plan rig-v20-resume/cinema-plan-v22.json --out /tmp/v22-motion --fps 30 --width 270 --height 480 --samples 8 --cinema-v22
blender -b -t 4 --python-exit-code 1 --python rig-v19/demo.py -- --out /tmp/v22-fhd --mode motion-qa --motion-action walk --motion-seconds .4 --width 1080 --height 1920 --samples 8 --fps 60 --quality --cinema-v22
python rig-v20-resume/verify_motion.py --frames /tmp/v22-fhd --fps 60
```

The new cloud workflow runs native dialogue and Full HD 60 FPS silent walking tests. Visual realism and performance quality are not inferred from passing math/clock tests.
