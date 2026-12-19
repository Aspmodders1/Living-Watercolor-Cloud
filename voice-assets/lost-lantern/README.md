# Selected original Hindi voice cues
Svara neural Hindi audition v1, repaired on 2026-12-19, for the original Lost Lantern story. All 11 clean PCM WAV cues and the verified sample clock are stored here so a subsequent render/phoneme stage need not regenerate speech. Run the loader against `v2/story.json` and this directory. The developer chose Svara provisionally because the style-tag and distinct male/female speaker controls plus the complete story recognition screen were favorable.

- 24 kHz PCM mono, 32.5 s speech, exact 60 s story schedule.
- Technical pack QA passed; 11/11 automated Hindi recognition screen passed after a targeted retake. Mean per-cue CER 4.54%, not a claim of flawless pronunciation or a human emotion rating.
- No real voice clone or paid API. Source model / codec / quantization revisions recorded in manifest. See `voice-svara/README.md` for attribution and deployment terms.
- This directory contains selected cues only; full raw takes, mixed track, and detailed archive were saved separately. The take history in voice-pack.json references those archived files. Human listening quality has not been independently certified.
- Workflow evidence: https://github.com/Aspmodders1/Living-Watercolor-Cloud/actions/runs/50463092931
