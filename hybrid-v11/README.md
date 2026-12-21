# Hybrid V11 painted-pose experiment
V10 review found apparently correct joint math did not produce naturally acting limbs or facial expressions. This is a distinct prototype, not a replacement for V10 or the story render system.

## Approach
- Eight independent right-facing three-quarter walking drawings with real painted limb silhouettes, shoes, cloth folds and arm positions. Each exposed pose retains its complete painted character; support-sole coordinate is stabilized through each half-cycle and the camera moves independently. Reject whole-body mesh and motion-vector interpolation for walking: local visual QA showed ghost limbs, folds and duplicated heads.
- Four independently drawn sit-to-stand poses with forward anticipation, knees bending, hips descending and hands resting on thighs. Shared planted-foot landmark; eased progression. Alpha-aware landmark morph with single signed-distance silhouette is used only for relatively stable sitting topology and facial closeups.
- Four independently painted portrait expressions (neutral, warm smile, concern, quiet sadness), aligned via facial landmarks and blended in pose space. Close framing avoids the visible crop edge of the earlier torso portrait. This is not phoneme animation.
- Three original production atlases in quality-96 WebP. The courtyard is reused from the earlier V10 branch.

## Run
```sh
python -m pip install Pillow numpy scipy
python test_natural_pose_v11.py
python natural_pose_v11.py --out output
```
Output: silent 11.2-second 720x1280 30fps QA clip. Five mechanical QA checks cover asset counts, walking body framing, stance anchor consistency in each half-cycle, seated foot anchor/timing and representative rendered pose transitions.

## Important remaining quality issues
Walking uses eight held painted drawings per 1.35-second cycle (limited animation, not fully fluid 30 distinct poses/sec). The eight drawings are generated, not validated motion capture, and may have slight identity/cloth detail differences. The remaining motion interpolation artifacts were rejected when observed. Sitting and face transitions can retain some small texture variation; the face is not fully animated with phonemes, fingers are not independently articulated, and bench geometry is still simple. Contact calculation is in drawing coordinates, not a 3D physics or force simulation. The frame-count/anchor tests do not certify the 90% visual quality target. Do not use this prototype to release Part 2. No changes to production V9 or main.
