# Living Watercolor Cinema V7

V7 adds a story-wide continuity ledger, safe camera tracks, edit selection, and a procedural soundstage on the original V6 natural-motion rig. The older engines and all recorded Hindi voice/phoneme assets are unchanged. The existing mobile job endpoint and scoped token continue to work.

- **Identity:** the actual resolved paint profile must match the catalog, including the declared wardrobe. All chapters share one ledger. Same-place scripted shots with the same actors retain staging even when the dialogue order reverses. Normalized aliases prevent case/width variants from producing another actor. Returning locations use a stable stage seed; lighting and weather may change. Explicit JSON staging, wardrobe changes, and character screen-direction changes are not silently overwritten; review warnings flag discontinuity.
- **Camera:** deterministic authored-time track, gentle lead-in/settle toward speakers, protected whole-body envelope during physical actions and protected upper body in quiet dialogue. All heads and meaningful hands/props remain in the crop if they are in the source stage; stage overflow is separately reported. Fractional resampling avoids integer-pixel shake. No free-running camera randomness. Automatic composition replaces previous shot-specific camera hints in V7.
- **Edits:** cut on same setting or immediate dialogue. Quiet setting changes use <=0.42 s textured-paper transitions finishing before incoming dialogue; fade through paper rather than showing two faces on top of one another. No additional frames or audio delays.
- **Sound:** location/weather beds, light original synthesized tonal score, gait/hug approach/release footfalls, jump landings, cloth and lantern contact cues. Event onsets use the V6 gait/contact clocks. Bed and SFX duck 12 and 6 dB during dialogue, smooth attack/release; the pre-mix voice PCM is not changed. Existing final loudness master remains in the explicit render path.

## Tests, no video or audio outputs
```sh
python -m unittest discover -s cinema-v7 -p test_cinema.py -v
python cinema-v7/qa_cinema.py --out cinema-output
```

The QA reads cached voice PCM in memory but saves only JSON and individual contact sheets. It includes actual V6 posed geometry sampled at 60 Hz for camera coverage, repeated-setting/identity tests, precise SFX sample points, and speech/background separation measurements. It is not a perceptual animation or sound-quality rating. New neural voices remain experimental; full V7 rendered performance and mux require an explicitly requested render and listening/viewing review. The renderer is 2.5D and not a photoreal generative-video model.

## Mobile
Existing `plan-only` workflow now reports continuity, camera safety, proposed edits, and SFX timings without synthesizing voice or rendering a movie. `motion-qa` remains the proven V6 pose / collision QA. The three explicit render modes now target V7 output (never started on push).
