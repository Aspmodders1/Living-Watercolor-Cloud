# Living Watercolor — Natural Body Motion V6

Separate opt-in engine; V1–V5, Hindi voice WAVs, phoneme timing, character identities, mobile panel and previous workflows are unchanged. The V6 QA workflow creates numbers and still-pose images only. It does **not** synthesize speech, start a film render, or modify user content.

## Implemented

- Scene-level paired choreography: approach steps, hold, release and return steps; matching partner-local wrist anchors; age/height/build-dependent stance search and a reachable side-embrace fallback. An explicitly busy partner, too-short hug, or impossible contact is rejected before rendering.
- Fixed-length 2D arm and leg IK. Grounded foot anchors during walk/crouch/sit/stand; run flight phase, toe pitch and velocity-dependent swing, jump anticipation/extension/flight/landing/recovery; bench-height hip contact and continuous sit-to-stand hold through the authored gap.
- Independent wrist and four finger chains plus thumb, continuous curl/spread, object handle anchored to exact wrist contact, held prop maintained outside the torso during a jump.
- Emotion-dependent torso posture, breathing, head/eye direction, 2.5D face turn. Acoustic mouth shape, speaker isolation and sample clock are never changed.
- Collision prevention: head clearance/neck adjustment and free-gesture rerouting around another head. Conservative head/torso/arm/lantern proxies and preflight reject obstructed or unreachable staging. Intentional hug contact uses separately painted rear/front arm layers.
- V5 render bridge with V6 director and rig; CheckedDirector verifies sampled collision/contact before an explicitly requested future render.

## No-video verification

    python -m unittest discover -s motion-v6 -p test_motion.py -v
    python motion-v6/qa_motion.py --out motion-output --stills

The audit evaluates the actual existing aligned soundtrack's scene clock at **120 Hz**, checks both bone lengths, planted foot slip, double-foot projected balance, contact errors, collisions, and adjacent joint motion including elbows; compares every mouth sample to the unchanged phoneme timeline. It additionally tests 36 unique age/build combinations from the nine existing characters at 24 Hz. Still-pose sheets enable human visual inspection without making a video. All diagnostics use 720×1280 stage units, not output pixels.

For later explicit rendering of an existing validated story/catalog/alignment, use:

    python motion-v6/render_v6.py --out v6-output --width 540

Do not run this when only motion QA is requested.

## Honest boundaries

This is an original stylized screen-plane 2.5D rig, not a 3D mesh, rigid-body simulator, motion-capture system, or photorealistic animator. Collision checks use projected enclosing ellipses and sampled segments; arbitrary separated-depth staging, clothing silhouette intersections and complex crowd scenes need additional authored constraints. Fingers are articulated in the drawing plane. A side-embrace uses one contacting arm on each character when two arms cannot reach. The supported actions are the existing scripted action API; it does not invent unrestricted actions from prose. Naturalness is a visual/subjective goal, not a quantified percentage. No actual V6 video is encoded as part of this checkpoint.
