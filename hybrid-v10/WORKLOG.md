# V10 development checkpoint

Approved visual direction: original cinematic watercolor/gouache character and painted backgrounds. Prototype rendered 10 seconds, 720×1280, 30 fps; video decode and four rig unit tests passed. Prototype has only local deformation of a single pose; NOT production-ready.

## Next development phases
- [ ] Research and analyze legal/open pose and motion references (walk, run, sit/stand, turn, reach, gesture, hug), including feet, hips, joints, silhouette, balance, anticipation, follow-through and timing. Build original pose/gesture assets and document provenance. Avoid copying protected character designs.
- [ ] Articulated painted-character rig: consistent front/side/three-quarter identity, layered limbs, stable joints, contact/IK, hair/clothing secondary motion; tests for drift, clipping, continuity and geometry.
- [ ] Face asset/landmark and emotional expression system: blink, gaze, brows, cheeks, smile, sadness, worry, surprise, and viseme mouth variants; analyze and test separately. Reuse existing V9 acoustic speech alignment, not fabricated lip timings. No new paid or quota-heavy voice requests.
- [ ] Integrate a bounded independent test renderer with camera, lighting, scenes, and sound. Iterate using short clips, inspect actual frames, motion and audio, fix defects, retain reports and artifacts. State limitations honestly.
- [ ] Summarize actual progress with commit IDs, test outcomes and remaining work. Do not mark complete on a failed or unverified test.

Scope: branch only. Do not modify main, mobile panel, V9 production, Part 1, or make Part 2. Maintain the approved V10 art direction. CPU/GitHub cloud, no phone workload or paid services. Prototype assets are preserved in the user's private source pack; materialize them when needed. Do not put private credentials or links in repository.
