# Hybrid Anime Engine — V0.1 development prototype

Separate engine within Living Watercolor Cinema, based on the existing development branch. Original characters Ari and Mira are flat, layered transform rigs; Blender provides 3D forests, ruins and rooftop architecture, camera and shadows. Two supported directions: **Emotional Anime Story** and **Anime Action Cinema**. All prior watercolor source and assets are preserved.

## Story-only planning / zero-video-AI design
A Gemini free-tier text model can convert a user story into a validated, bounded JSON shot plan (2–60 seconds). It selects only available places, cameras and actions. It does not generate images, audio or video. The key remains an environment variable; select an actually available free-tier text model using GEMINI_MODEL. No automatic retry, alternate provider or paid fallback. If Gemini is unavailable, use a manual JSON plan or a clearly labelled fixed demo, rather than claiming that the script understood the story. No live Gemini request was needed for tests.

```sh
# From repo root; optional text planning only:
# export GEMINI_MODEL=...  # select a current free-tier text model from AI Studio
# export GEMINI_API_KEY=... # configure securely; never commit
python3 anime-engine/plan.py --mode emotional --seconds 30 --story "Two friends reconcile in a forest" --out plan.json
# No API at all, fixed original test:
python3 anime-engine/plan.py --demo --mode action --seconds 12 --out plan.json
# Actual rendering on a suitable Blender host (new empty frame directory):
blender --background --python-exit-code 1 --python anime-engine/render.py -- --plan plan.json --out frames --width 540 --fps 30
python3 anime-engine/encode.py --plan plan.json --frames frames --out output/demo.mp4 --fps 30
```

Use --landscape on Blender if desired. Supports 30fps and up to 60s; full 60s throughput is not yet benchmarked. The smoke workflow runs 2-second previews at 8fps/240px for both modes and reuses the repository's existing verify.py for portrait H.264/AAC integrity and motion checks. Download the QA artifacts when the tests succeed. This is development/testing only, not an unlimited free production video farm; use your own permitted rendering host for sustained production, and follow provider quotas/terms.

## Known limitations
This is not a generative anime model. The two simple 2D rigs remain front-facing with limited limb and expression animation; preset actions do not constitute full fight choreography, IK, detailed anime artwork, individual hand contact, arbitrary scene synthesis, natural Hindi dialogue, phoneme lip-sync, or automatic arbitrary character generation. Current audio is quiet procedural wind/foley, not music or voices. The planner only understands free text when a supported Gemini text request succeeds; it is not yet tested live. Existing watercolor voice and art work are preserved for future integration, not claimed as integrated. Use the manual shot schema to extend and review before rendering. Full production quality is not established by machine QA.
