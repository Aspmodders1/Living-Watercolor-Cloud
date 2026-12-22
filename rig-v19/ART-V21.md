# V21 original art and acting pass (2026-12-22)

Opt-in with `--art-v21`; V19/V20 remains the default and the earlier approved V18 artwork is untouched. This is an original procedural character prototype, not a finished painted film or a recreation of another creator's style.

Changes: fitted asymmetric part and scalp coverage, smaller eye geometry/apertures, embroidered-looking cloth surface and placket, five bounded hair/hem shape keys, warm/cool studio lighting and expanded set, depth of field in close-ups. Quintic acting envelopes combine emotion and gaze with the existing Hindi phoneme controls; speech PCM is not regenerated or modified. A silent reaction uses a single surprised inhale rather than cycling mouth shapes. Hair and hem motion are procedural follow-through, not physics simulation.

Local validation: 4 acting, 8 rig and 9 edit clock tests passed; prior and V21 variants each passed actual evaluated Blender geometry QA. V21 checks 47 bones, 108 skinned objects, 28,475 normalized vertices, 756 evaluated meshes, seven poses, scalp radial coverage at sampled vertices, three cloth and two hair shape keys, and 120 unchanged jaw/round/wide/press samples. Real cached Hindi cue contains 46,560 samples. Original and V21 face stills visually inspected: scalp gap reduced, eye size adjusted, collar and shirt details improved; proportions, mouth anatomy, shading, painted character fidelity and motion realism still need work. No professional-quality score is claimed.

Run the actual video and full-HD/60 FPS technical tests:

```sh
python rig-v20-resume/render.py --plan rig-v20-resume/art-plan.json --out /tmp/art-dialogue --fps 30 --width 270 --height 480 --samples 8 --art-v21
blender -b -t 4 --python-exit-code 1 --python rig-v19/demo.py -- --out /tmp/art-fhd --mode motion-qa --motion-action walk --motion-seconds .25 --width 1080 --height 1920 --samples 4 --fps 60 --quality --art-v21
python rig-v20-resume/verify_motion.py --frames /tmp/art-fhd --fps 60
```

The first is a dialogue integration smoke test; the second is a short silent resolution/frame-clock test, with deliberately low render samples. Neither is a publication-ready one-minute film. GitHub Actions `art-v21-qa.yml` repeats both, plus geometry and unit tests, on the development branch.
