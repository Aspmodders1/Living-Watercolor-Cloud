# Living Watercolor Cinema — OmniRoute Brain (V26 prototype)

This optional module does not change V25 or re-render the film already queued.
It replaces manual story/shot planning with a strict, bounded JSON compiler
over the existing **real 3D** room + two visible V24.5 cast prototypes. Father
and Narrator remain offscreen. It will not invent missing actors, locations,
motion or phonemes.

## Mobile workflow (GitHub Actions)
1. Run **OmniRoute Cinema Brain** (Actions → Run workflow). Enter your idea and
   target seconds (10–900). The ephemeral public-repo CPU runner runs official
   Ollama and a pinned OmniRoute container with a fresh local-only route. No
   API account, no paid inference or billing fallback. The model is Qwen2.5
   3B Q4, a small local prototype; any unexpected schema is rejected. The
   generated scene/voice plans are in the run artifact. This job needs public
   runner capacity and model/image download access; it isn't always-on hosting.
2. For a chapter, run **Render OmniRoute planned chapter** with the successful
   planning run ID and chapter name. By default max_new_voice=0 (verified
   voice cache only). New requests are permitted only when existing Google TTS
   free quota is confirmed and bounded at 1–12. Reuses existing repository
   secret; no secrets printed or uploaded. If quota/voice/alignment fails, the
   run stops; it does not charge another provider or invent a lip-sync track.
3. The chapter workflow compiles the actual verified PCM and acoustic alignment
   into the existing V25 manifest. It renders actual 720x1280 30fps shot jobs
   and merges/decodes through the existing finish.py. The generic chapter
   does not automatically synthesize BGM. An already owned or licensed 24kHz
   mono PCM bed can be supplied to compile.py --bgm. Original Band Kamra V25
   retains its previous score.

Planning 1, 2, 10 or 15 minutes generates separate <=60-second target chapters
with previous chapter continuity. Actual timing is measured only once real
speech exists. Multi-chapter full-video assembly is not yet automated; render
each chapter individually. The client restricts content to the existing two
original 3D prototypes/presets, not arbitrary animation and not a Veo model.

## External OmniRoute
Use a configured dedicated free-only provider/model, not auto or auto/cheap.
Set OMNIROUTE_BASE_URL (HTTPS remote, or HTTP loopback), OMNIROUTE_API_KEY
(secret), OMNIROUTE_MODEL, exact OMNIROUTE_FREE_MODELS allowlist, and
OMNIROUTE_FREE_CONFIRMED=1 after checking provider free quota and disabling
paid failover in its dashboard. Client queries catalog pricing and rejects
unknown/nonzero price. A local model uses OMNIROUTE_LOCAL_ONLY=1 only on
loopback with localcinema/ prefix. Catalog metadata is an additional guard,
not a guarantee of provider billing if operator configures the server wrongly.
No redirect, no account rotation and no retries after quota or auth errors.
Never add upstream keys to repository, prompts or public workflow inputs.
Do not expose router dashboard publicly.

Examples:
```bash
python omni-brain/test_brain.py
python omni-brain/brain.py --idea-env --seconds 60 --out ai-plan
python omni-brain/voice_job.py --plan ai-plan/chapter-01/scene-plan.json --out voices --max-new 0
python omni-brain/compile.py --plan ai-plan/chapter-01/scene-plan.json --voice-source voices --out prepared
```

Sources: upstream official OmniRoute API Reference, OpenAI Compatibility and
Local Ollama Docker guide at github.com/cheaper-inference/OmniRoute.

The repository and workflow artifacts are public; do not enter private
personal information, unpublished confidential material or credentials in
manual workflow inputs. Generated chapters are not published to YouTube.


### Duration-aware planning (V26.4)
The planner estimates Hindi speech length from nine previously verified V25 speech recordings, their role-specific words/second rates, and the exact compiler inter-cue/ending gaps. It rejects drafts outside ±18% (minimum ±2.5 seconds) of a chapter target, with insufficient cue/shot variety, repeated lines or invalid first hooks. At most two local-only content repairs; HTTP/quota/auth/network failures still stop immediately. `planning-report.json` contains target seconds, estimated speech/total seconds, Hindi word count and calibration provenance for each chapter. These are estimates from a small sample, not new TTS measurements. An actual compiled render still uses WAV clocks; no automatic speed-stretching, and narrative continuity must be reviewed. Cached regression is separate from actual model inference.
