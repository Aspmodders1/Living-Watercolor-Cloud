# Living Anime Studio — Hybrid Anime V0.2
Original hybrid engine inside the existing Living Watercolor Cinema repository. The old watercolor project and V0.1 renderer remain intact; V0.2 lives on `hybrid-anime-engine`.

## Changes
- Two distinct hand-authored illustrated anime cast designs with layered hair, facial highlights, eyes/irises/catchlights, brows, lips, expressive mouth shapes, tears, coat panels, seams, cuffs, boots and fingers.
- Independent shoulder/elbow/wrist and hip/knee/ankle planar two-bone IK; planted-foot gait targets, crouch, jump arc, windup/strike/recovery, dodge, block, comfort and gaze. Blinks, emotional brows, head tilt, trailing scarf and hair, action flash when strike nears the other head. Camera framing uses actor bounds for two-shots, deliberately framed close-ups for reactions.
- Original real-geometry forest, ruined courtyard and rooftop sets with distance color layering, ground contact cues, pastel sky and cinematic camera.
- 16 action presets, eight facial emotion states; editable JSON. Original wind and non-musical foley. No paid video model, no image/music service or AI credits required for render. No claim of professional studio quality.
- Mobile HTML studio is a single standalone file with no dependencies, no external script, draft persistence, Hindi/English story, duration 6–60, emotional/action modes, aspect ratio and planner choice. A GitHub write can submit the JSON request; no server/API key is used to render.

## Mobile interface
Open `studio/index.html` as a local HTML page in a compatible browser (or deploy that same static file to your approved website host). It is not automatically a published GitHub Pages site.
1. Enter story, mode, duration, aspect and planner.
2. **Rules** is no-AI keyword planning with a limited fixed action library; **Gemini** requests an optional explicitly selected text-only model if the repository is configured. A fallback is reported as rules-fallback if Gemini fails or isn't configured. The full validated plan is not a claim of unrestricted story understanding.
3. For no token: Copy request JSON → open **GitHub में edit** → replace `anime-engine/requests/story.json` → commit on `hybrid-anime-engine` (not main). A push triggers the story development preview. For in-page submission use a fine-grained repo token with Contents write, Actions read; token stays in page memory, only sent to api.github.com, never in JSON or localStorage. Story is public when committed to this public repository. Draft is remembered on-device where browser storage is supported.
4. GitHub Actions job artifact `anime-story-preview` contains `plan.json` (full timeline up to 60s), `preview.json`, actual **6-second max development preview MP4**, and reports. After submission click Refresh job status or Open GitHub Actions. Artifacts expire in 3 days.
5. Optional Gemini: set Actions secret `GEMINI_API_KEY` and repository Actions variable `ANIME_GEMINI_MODEL` to a currently available free-tier text model. Verify project billing/free-tier limits yourself; no live requests are made by normal smoke QA. No other model/provider is substituted.

## Actual render, no video generation API
Run on a suitable permitted Blender rendering host (Blender 4/5, FFmpeg, Python 3). A new empty frame directory is required.
```sh
python3 anime-engine/request.py --request anime-engine/requests/story.json --out job
blender --background --python-exit-code 1 --python anime-engine/render.py -- --plan job/plan.json --out frames --width 540 --fps 30
python3 anime-engine/encode.py --plan job/plan.json --frames frames --out output.mp4 --fps 30
```
For landscape, add `--landscape` on render. Duration up to 60 seconds is permitted by plan validation, but full length/30fps speed is not yet benchmarked. GitHub-hosted workflow is bounded software development/test only; it is not an unlimited production video service. For sustained production choose a suitable permitted dedicated render host. Smoke workflow runs only on code changes; request changes run the story preview job.

## Tests and limitations
```sh
python3 anime-engine/test_plan.py
python3 anime-engine/test_v02.py
node anime-engine/studio/test_ui.js
```
The JS test mocks the DOM/GitHub API—no browser token transmission. Actual Android/browser behavior, live authenticated submission and free-tier Gemini request require verification. Story-to-plan-to-preview integration is tested in CI via committed public sample request. Frame decoder verifies motion, format, duration, audio alignment. Numerical IK tests check segment lengths and finite poses, not biomechanical realism. Camera uses actor bounds in two-shots. Planar front/three-quarter cutout illustration is not full 360-degree skeletal anime. Physical hand contact and collisions remain limited, actions are curated, not photorealistic motion capture; no dialogue or Hindi phoneme lip-sync in this separate engine yet. Existing Watercolor voice/assets not changed. Verify artistic quality before publishing.
