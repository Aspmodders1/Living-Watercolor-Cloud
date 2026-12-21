# V12 → V13 local encoded-video analysis
The V12 original 21.2-second QA video and V13 24-second QA video were decoded at 144×256, 30 fps. Within the matching gait shots, mean absolute consecutive RGB frame difference was measured (0–255), excluding inter-shot boundaries. The 95th percentile is a frame-change metric, **not** a subjective animation-quality score. Shots differ in duration, scale and trajectory, so data should not be interpreted as pure algorithm-only effect.

| View | V12 P95 | V13 P95 | V12 P95/median | V13 P95/median |
|---|---:|---:|---:|---:|
| Front | 3.5998 | 0.7461 | 4.415 | 1.310 |
| Side | 5.8930 | 1.6583 | 2.462 | 1.252 |
| Rear | 3.4152 | 0.5788 | 4.380 | 1.208 |

Visual inspection found topology distortion in initial side-walk landmark-morph trials. These were rejected in favor of a dedicated, layered four-limb painted rig. Side stance ankle x + world x stays constant in the source rig throughout the planted interval (max measured consecutive horizontal drift <0.000001 source-scale pixel; rendered foot-pivot and shading are separate). Front/rear still use matched drawings; small deformation at overlapping limbs is possible.
Cup initially duplicated a remnant below the table contact; the table region was restored from adjacent original wood pixels. Final scene uses exactly one isolated cup and the same continuous arm, from pickup to return. Max ownership-switch centre displacement was 0.079009 source-scale pixel; no abrupt whole-pose swap. Max per-frame cup displacement in the faster lift was 6.306864 source-scale pixels.
The dialogue uses the original exact aligned utterance. Quiet intervals were faded out; high-band transient restoration retained 0.999627 waveform correlation with original. Peak adjacent-sample difference decreased from 0.30838 to 0.28695 normalized PCM units. Encoded audio correlation with restored track 0.999952. No added background music, impacts or foley during speech. These numbers do not prove human-perceived artifact elimination; a listening review by the user is recommended.
Final local decode: H.264/AAC, 720×1280, 30 fps, 720 frames, 24.0 seconds. Six automated tests passed. All eight scenes render; pair, fingers and discrete emotions are retained from V12. No Part 2 or full story generated.
