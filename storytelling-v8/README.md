# V8 — Off-screen Hindi storytelling
Adds a dedicated narrator to the established V7 cinema renderer, using the same mobile control panel and explicit cloud job modes. **QA does not create audio or video.**
 
## Write the story
```text
शीर्षक: जंगल की आहट
वाचन: चालू
वाचक-आवाज़: पुरुष
स्थान: जंगल
पात्र: राम
वाचक [रहस्य]: राम ने जंगल में अजीब सी आहट सुनी। उसने रुककर पूछा...
राम [चिंतित]: कौन है वहाँ?
विराम: 0.6
वाचक [डर]: फिर अचानक सब शांत हो गया।
स्थान: कमरा
पात्र: राम
वाचक [गंभीर]: राम घर लौट आया।
```
Use चालू (authored narration), बंद (omit narration), or संकेत (add a factual first-speaker introduction when a scene starts with character dialogue). Existing authored narration is never repeated or automatically rewritten. Choose पुरुष/महिला once for the whole story. Supported narrator emotion directions include शांत, रहस्य, डर, गंभीर, दुखी, खुश, भावुक, उत्साह. For narration-only shots, declare the visible actors with पात्र. Each intentional विराम is 0–3 seconds. Keep scenes short; estimated scene duration is capped at 20 seconds.
 
## Behavior
- Off-screen narrator is not an actor. Only the exact current character's phoneme track can drive visible lips.
- Narrator and dialogue have a single, sequential 24 kHz PCM clock. Speech is never truncated or sped up; actual accepted recording lengths control final timing. Role switches normally have a 230 ms gap and same-role cues 180 ms; explicit pauses are additional. Action length and scene framing may introduce longer quiet moments.
- V7 continuity, camera movement, transition selection, background music ducking, and real sound effects remain available. Narration participates in the audio mix and subtitles but not in visible mouth motion.
- New text needs explicit script-neural mode, using the existing Svara Hindi backend. Narrator role, gender, emotional direction and generation seed are fixed intentionally; the backend does not guarantee identical voice timbre. No external paid API is introduced. Cached mode accepts narrator takes only if role, exact text, gender and emotion match; character recordings are not reused as narrator in production.
- Narration is authored by the user; the engine does not invent unseen story events. The optional introduction mode only identifies the first speaker.
 
## Verification
Run `python -m unittest discover -s storytelling-v8 -p test_storytelling.py -v` and `python storytelling-v8/qa_storytelling.py --out narration-output`. QA uses original cached PCM as timing fixtures, with real V6 pose controls, V7 soundstage and camera; it is not a new narrator audition. No new recording or video is generated. Fresh neural narrator emotion/pronunciation/timbre and complete rendered playback still require human review before production.
