# Living Watercolor V14 — natural-motion focused QA

Two targeted changes to V13: a calibrated side gait and reach/grasp/sip/return.
V13 face animation, voice, lip sync, main branch and released story remain unchanged.

## Motion references
- Endless Reference, young adult female walk, front/side slow-motion: https://www.youtube.com/watch?v=G8Veye-N0A4 (located as motion study reference; not downloaded or reproduced).
- Federal University of Minas Gerais, normal gait phases: https://www.youtube.com/watch?v=Qjj84musSpk (published description and phase references).
- Animator Island, weight transfer: https://www.animatorisland.com/secret-of-animation-walks-simplified/
- Physitrack, reach/grasp/place cup: https://uk.physitrack.com/home-exercise-video/reach-to-grasp-and-place-cup
- Visual side-view stance-phase photographs returned by image search were consulted for heel, flat, heel-off and toe-off relationships. No third-party pixels are included in engine assets.

## Implementation
- Original painted pants transported along a continuous curved centerline in premultiplied space. Rigid shoes and wrist art, heel/toe ground anchors, realistic smaller knee bend, opposing arm movement, fixed camera for a physically advancing body.
- Original painted closed grasp registered to the wrist, independent fixed cup/table contact and reaching path, smooth pickup/release hand shapes. Table raised and cup moved closer for realistic reach. No simulated fluid.
- 60 independent time samples/s for changed shots, original V13 closeup at 30 fps retained exactly (each original frame repeated once in 60 fps output).
- 2D painterly artwork with articulated anatomical geometry, not 3D motion-capture or a general-purpose 3D body model. Minor overlap artifacts may remain. Objective contact/joint tests do not certify human-perceived naturalness.

## Run
```sh
python -m pip install Pillow numpy scipy
python test_v14.py
python render_v14.py --out output --fps 60 --focus
python validate_v14.py output
```
