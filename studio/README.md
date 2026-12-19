# Living Watercolor Studio V5
Original procedural portrait watercolor filmmaking, CPU only, no paid API required. V1–V4 remain untouched.

**Mobile:** open Actions → Living Watercolor V5 Studio → Run workflow. Demo uses the exact prior approved recorded WAVs, not robot TTS. Choose 360 / 540 / 720 wide (9:16), 1 or 2 shutter samples. Download the finished artifact. The standalone `mobile/index.html` is a local writing/copy panel; authorization/launch happens on GitHub, never by storing an access token.

Modes:
- **demo:** real 39-second five-scene, two-chapter animation with prior Hindi speech and acoustic timing.
- **script-cached:** use exact text from the original demo recording library (recast speaker IDs are provisional, not voice cloning).
- **script-neural:** new Svara neural Hindi takes, up to two attempts per cue, ASR/technical screen followed by acoustic CTC alignment; fails closed if speech or alignment is weak. CPU downloads and runtime can be substantial; model availability and fresh dialogue quality must be confirmed by an actual run.
- **plan-only:** screenplay and deterministic cast JSON, no audio/video generation.

Screenplay example:
```
शीर्षक: मुलाकात
स्थान: बगीचा
तारा [खुश]: डरो मत। मैं तुम्हारे साथ चलूँगी।
क्रिया: तारा, wave, 0.3, 2.0
आवाज़: तारा, female
स्थान: कमरा
आरव [चिंतित]: यह मेरी लालटेन है! मैं रास्ता भूल गया हूँ।
```
Every spoken line uses a speaker name; location and explicit emotion cues are supported. Arbitrary unstructured prose is not an automatic scene interpreter. Script actions support sit, stand, crouch, jump, wave, hug (partner), turn; prop interactions require the validated JSON staging form. Voice gender is explicit, default male for unknown names. Profile identity stays fixed by seed/name. Scene length is 3–20 seconds, max 3 script speakers, maximum 30 min authored and expanded audio. Plan long videos as many scenes, not a single long line. Process chapters of at most 30 authored seconds; final exact PCM is joined before one AAC mux. Long planning arithmetic is tested at 5/10/15/30 min; full 30-minute rendering is not benchmarked. Runner wall time limits apply.

JSON staging example: `demo-story.json`. New original room/garden/market/river visuals, layered atmosphere, paper grain; physical poses use continuous action curves and the V4 age-aware rig. Turn is a stylized frontal lean/gaze, not a complete 3D turn; hug is a two-character stylized approximation, not collision-solved 3D contact. Contacts for the lantern use an exact wrist anchor and transfer ownership at the authored handover. Camera auto-framing blends between establishing, wide action and speaker-medium. Audio/phonemes retain the source sample clock. Subjective acting quality, realism and voice casting still require human review.

Local: `python studio/render_studio.py --out studio-output --width 360`. Test: `python -m unittest discover -s studio -p test_studio.py -v`.
