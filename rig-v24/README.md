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
