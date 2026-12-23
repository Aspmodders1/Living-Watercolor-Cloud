# V24 dressed donor and motion audition

Keeps the approved V23 head and the existing original world/rig. The CC0 donor body is reassigned to 47 original rig bones. No unclothed donor render is produced.

- `body.py`: localized rest-edge constraint repair (finger webbing), material region assignment.
- `pose.py`: parent-relative roll transport; avoids near-180-degree shortest-rotation flips in the dense body mesh.
- `locomotion.py`: relaxed arm swing, projected palm axes, original planted-foot targets.
- `audition.py`: dressed prototype with separate woven top, trouser panels, cuff and shoe surfaces, V23 head, 52 actual Blender mesh pose evaluations and sample views.
- `QA-V24-BODY-2026-12-22.json`: actual local evidence, copied from Blender output.

Run from repository root:
```sh
blender -b -t 6 --python-exit-code 1 --python rig-v24/audition.py -- --out v24-output/stills --samples 12
blender -b -t 6 --python-exit-code 1 --python rig-v24/audition.py -- --out v24-output/walk --mode walk --fps 30 --seconds 1.18 --width 270 --height 480 --samples 6
```

The dense mesh is retained as the numeric QA proxy and hidden in final renders; separate visible garment and skin meshes have their own artistic fitting. Thus the numeric edge checks are **not** a proof of garment collision, lip sync, hand contact, foot contact, fabric simulation, or naturalness. This is a technical prototype. Keep V23 fallback and do not award full acceptance points.

## V24.2 pickup, lift, place and release prototype

`neckline.py` fits only the existing V23 below-jaw neck into an open woven collar, replacing the extra skin cylinder. `grip.py` uses calibrated wrist/finger radii and a staged side approach with exact-length phalanges; the cup remains on the table until attached. `qa_grip.py` checks 121 consecutive 30 FPS samples on the evaluated donor proxy. `qa_visible_grip.py` independently tests the actual evaluated subdivided visible panel. `calibrate_grip.py` records a deterministic fitting method; do not confuse radial vertex clearance with physics or photorealism.

```sh
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_grip.py -- --out v24-grip-proxy.json
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_visible_grip.py -- --out v24-grip-visible.json
blender -b -t 6 --python-exit-code 1 --python rig-v24/audition.py -- --out v24-cup --mode cup --seconds 4 --fps 30 --width 240 --height 426 --samples 4
ffmpeg -framerate 30 -i v24-cup/%05d.png -c:v libx264 -pix_fmt yuv420p V24.2-Cup.mp4
```

The local QA results are recorded in QA-V24.2-GRIP-2026-12-22.json. The 2mm threshold is a sampled numerical tolerance, not a claim of zero physical intersection. Clothing, cuffs, triangle collisions, table legs, whole-character collisions, visual acting and continuous-time clearance still need review.

## V24.3 two-character interaction prototype

`interaction.py` adds a staged handshake and experimental frontal/side hug paths; `interaction_audition.py` assembles two original dressed characters from the shared body rig with different colors and subtle head geometry, expression and blink timing. Handshake was rendered at 30 FPS (78 distinct decoded frames); the proxy and visible hand QA independently checked 79 consecutive poses. The calibrated handshake has zero sampled penetrations deeper than 2 mm against the opposing donor. This does not certify whole-character or clothing collisions. Hug remains incomplete, especially approach/release and garment overlap.

```sh
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_interaction.py -- --out handshake-proxy.json
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_visible_interaction.py -- --out handshake-visible.json
blender -b -t 4 --python-exit-code 1 --python rig-v24/interaction_audition.py -- --out handshake-stills --samples 8
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_hug.py -- --out hug-proxy.json --side
```

See QA-V24.3-INTERACTION-2026-12-22.json for measured evidence. Do not use hug in production yet.

## V24.4 staged side embrace with continuous cloth

`embrace.py` provides a four-phase friendly side embrace: approach using sequential planted-foot steps, raise hands in separate horizontal/depth lanes, reach behind partner, settle onto fitted clothing, release in reverse. `cloth_motion.py` supplies an alternative joined shirt/sleeve/trouser panel, eased torso and collar, and pose-driven fabric tension/sway morphs that do not alter the exposed skin base vertices. The V24.3 handshake and earlier cup retain their prior wardrobe. This is a side embrace, not a complete frontal hug.

```sh
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_embrace.py -- --out embrace-donor.json --verify
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_visible_embrace.py -- --out embrace-visible.json --verify
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_cloth_motion.py -- --out embrace-cloth.json
blender -b -t 4 --python-exit-code 1 --python rig-v24/interaction_audition.py -- --action embrace --out embrace-stills --samples 8
blender -b -t 4 --python-exit-code 1 --python rig-v24/interaction_audition.py -- --action embrace --mode clip --out embrace-clip --fps 30 --width 300 --height 300 --samples 4
ffmpeg -framerate 30 -i embrace-clip/%05d.png -vf 'nlmeans=s=2:p=5:r=9' -c:v libx264 -pix_fmt yuv420p -movflags +faststart embrace.mp4
```

Final sampled pose QA is in QA-V24.4-EMBRACE-2026-12-22.json. The donor and actual visible cloth/skin panel each pass 145 samples at 30 FPS; the actual two panels have zero BVH overlap pairs, zero sampled penetration >2 mm, and held near-contact counts of at least 54/31 per character. Contact means sampled clearance within 4 mm, not a simulated force. No measured planted ankle motion. Fabric morphs move only shirt interior at the raw key level, with measured 2.526 mm maximum difference on the evaluated posed mesh; this is not physical cloth simulation. Head/collar/shoes, self-intersection, friction/contact pressure, continuous-time collision, photorealism, and frontal hug remain unverified. The character silhouette and neck/hem finish are still stylized.

## V24.5 face-to-face two-arm hug

`frontal_hug.py` creates an original 5.2s frontal embrace with both actors using both arms, separated high shoulder and low waist lanes, individual four-wrist contact calibration, and sequential anchored foot steps. The prior side embrace and cup retain the existing controllers/wardrobe. The fitted fabric has pose-driven tension/sway morphs, not simulated cloth mechanics.

```sh
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_frontal_hug.py -- --out frontal-qa.json --extras --verify
PYTHONPATH=rig-v24:rig-v19 python rig-v24/qa_frontal_motion.py --out frontal-motion.json
blender -b -t 4 --python-exit-code 1 --python rig-v24/qa_cloth_motion.py -- --action frontal_hug --out frontal-cloth.json
blender -b -t 4 --python-exit-code 1 --python rig-v24/interaction_audition.py -- --action frontal_hug --out frontal-stills --samples 8
blender -b -t 4 --python-exit-code 1 --python rig-v24/interaction_audition.py -- --action frontal_hug --mode clip --out frontal-clip --fps 30 --width 320 --height 320 --samples 4
ffmpeg -framerate 30 -i frontal-clip/%05d.png -vf 'nlmeans=s=2:p=5:r=9' -c:v libx264 -pix_fmt yuv420p -movflags +faststart frontal.mp4
```

V24.5 QA: 157 sampled poses, zero visible panel vertex penetrations >2 mm, zero inter-panel BVH overlaps, zero selected separate head/collar/shoe overlaps, minimum sampled gap +0.259 mm. A-L/A-R/B-L/B-R held near-contact vertex minima 61/22/57/56. Measured planted ankle slide zero; exact rig bone lengths. Includes both approach and release, not merely hold. No self-collision, hair/eye collision, continuous-time physics or simulated pressure certification. Wrist orientation can turn as much as 24.3 degrees per 30 FPS sample; visual timing remains stylized and requires further polish. Cloth morph max actual evaluated displacement 2.543 mm; raw skin vertex modifications zero. See QA-V24.5-FRONTAL-2026-12-23.json.
