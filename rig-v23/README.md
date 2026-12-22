# V23 realistic anatomy prototype (2026-12-22)

Reference review: the user's supplied video showed human-proportioned 3D heads, detailed hair/cloth, expressive faces, deep set design and varied camera angles. It was used only to identify general quality targets; the original footage, character designs, story, airplane scene, subtitles and other assets are not copied or included.

V23 takes a different approach from procedural V22. The new head and neck use a CC0 MakeHuman core base mesh and adult feminine morph, cropped, scaled and adapted into our own character Anaya. Sixteen licensed facial delta targets are retargeted to the existing exact Hindi cue clock; this is not a verified full Hindi phoneme model. A new hairstyle with independently constructed 3D strands, fitted brow hairs, eyeballs, teeth/tongue, and new shading/reading-room environment are original project components. Existing 47-bone motion rig and torso/clothing are retained for this initial portrait. No full CC0 body retarget, realistic clothing simulation or interactive multi-character shot is claimed. Existing V22 remains untouched.

Source: MakeHuman repository at commit a8bc2d54ff0ac92e78ff71431b1023eda42bf482, core assets under CC0 1.0 Universal. See assets/LICENSE.ASSETS.md and assets/SOURCES.md. No application source code was copied.

```sh
blender -b -t 4 --python-exit-code 1 --python rig-v23/validate.py -- /tmp/v23-geometry.json
blender -b -t 4 --python-exit-code 1 --python rig-v23/portrait.py -- --out /tmp/v23-demo --mode dialogue --fps 30 --width 360 --height 640 --samples 8
python rig-v23/encode.py --frames /tmp/v23-demo --output /tmp/V23-demo.mp4
```

The rendered dialogue uses the previously approved cached cue. The new voice is not regenerated; 30 actual frames/s, no optical-flow or duplicate-frame interpolation. Render QA proves frame and audio clocks, not professional quality. The next major improvement must use natural body/hand geometry and clothing, full-body rig retarget, and collision-aware multi-character acting.
