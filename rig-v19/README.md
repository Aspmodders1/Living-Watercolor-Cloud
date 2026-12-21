# Living Watercolor – V19 original 3D rig checkpoint

**Experimental backend, not a replacement for the approved V18 2D renderer.**
Original procedural geometry only; no reference-video textures/characters, no
paid APIs and no external model downloads. The aim is to validate four
engineering capabilities before the next art-quality pass.

## Four engineering stages
1. **3D rig.** Blender armature, 47 bones, skinned continuous arm/leg meshes,
   15 finger phalanges per hand, volume-preserving armature deformation, actual
   mesh head with integrated lip opening, 3D eye/lid/iris, independent keys.
2. **Body motion.** Exact analytic two-link IK, planted world-space feet with
   quintic swing, walk/run/sit/stand/stepped turn, pelvis transfer, arm swing.
   Joint length and contact verified at 120 Hz; render at 30 fps.
3. **Interaction.** Reach/wrap/lift/lower/release, actual hollow cup constrained
   to achieved wrist, cylinder-contact finger arcs, paired hand target and
   embrace. Analytic constraints; general mesh collision/force simulation is
   not yet implemented. The cup test grips/raises/sets down; not a drinking sim.
4. **Face.** 12 independent whole-mesh keys (including connected eyelids), deforming vertex pigment, real
   lips and oral cavity, separate gaze/eyelids/tongue, verified Hindi acoustic
   phoneme track using existing SHA256-checked 24 kHz recording. Character
   shapes are procedural stylized, not film-quality sculpting.

## Local use (Blender 4.3 tested)
From repository root:
```sh
python rig-v19/test_kinematics.py
blender -b -t 8 --python rig-v19/validate_blender.py -- v19-geometry-QA.json
blender -b -t 8 --python rig-v19/export_rig.py -- v19-character.blend
blender -b -t 8 --python rig-v19/demo.py -- --out v19-output --mode audition --width 270 --height 480 --fps 30 --samples 8
ffmpeg -y -framerate 30 -i v19-output/%05d.png -i v19-output/audio.wav -c:v libx264 -pix_fmt yuv420p -c:a aac -movflags +faststart -shortest v19-output/V19-Audition.mp4
ffmpeg -v error -i v19-output/V19-Audition.mp4 -f null -
```

Use `--mode full` for every action at 30 fps, `--mode still` for a face
visual check, `--mode sample` for single pose samples, or `--plan
rig-v19/example-plan.json` for a custom validated short shot sequence. A
different existing *verified* 24 kHz PCM cue can be supplied with `--wav`
and `--alignment`; SHA, sample counts and acoustic alignment are checked.
Only one speech shot is accepted by this prototype. New Hindi story generation
and the 10-character painted cast remain V18 functions; the 3D rig is an
additional explicitly selected backend, not auto-enabled on old stories.

## Cloud / continuation
GitHub Actions workflow **V19 3D Rig QA** on hybrid-v10-development:
push runs a short CPU geometry/audio test and exports the editable blend.
Manual mode `audition` runs the longer 30fps action sequence; CPU-based,
without Google API calls. V18 workflow and repository content stay unchanged.
The workflow uses standard Ubuntu Blender/FFmpeg. No source reference assets
are committed. Check CHECKPOINT.md before resuming.

## Quality gates still open
Professional original facial/body design, improved silhouette and realistic
cloth/hair, muscle/skin detail, full mesh-to-mesh collision, expanded distinct
3D cast, high-resolution motion renders, whole-story planner integration,
user-reviewed quality. A mathematically valid rig is not proof of the
reference video's artistic quality. Do not call the four parts production
complete until these four-part-specific quality gaps are addressed.
