# बंद कमरा — Part 1

An original Hindi suspense short, separate from the Priya–Payal series.
Uses V17 for the visible speaking girl and mother; the mysterious male
voice is deliberately off-screen. Original four-panel painted cutaways
are split into memory, photograph, closed door and latch views. Memory
has restrained coordinated breathing/foliage motion; props have camera
movement and lamplight. The hand-grab is conveyed by narration and
reaction / two-character staging; it is not a new full-contact animation rig.

The GitHub Actions voice job uses the existing GEMINI_API_KEY, named voices,
a bounded request cap, PCM technical screening and acoustic Hindi alignment.
It caches previously generated voice takes. No secrets are stored here.
The ninth line hit a Google quota limit; the separate finish workflow reuses the
eight successful Google clips, generates only the off-screen last warning with
Vachik Bhava, and acoustically aligns the visible girl and mother. One mother
cue had low evidence for a few constrained phonemes; the film uses listener
and door cutaways over those intervals instead of showing inaccurate lips.

Render locally on a cloud runner after downloading/unpacking the voice artifact:
```bash
python episode-bandbox/render_film.py --voice bandbox-voice-output --art episode-bandbox/art --out bandbox-film-output
```
Uses an original stereo score, scene-specific sound cues, Hindi captions,
720x1280 at 30 fps. The runtime depends on the spoken durations; moderate
pitch-preserving time compression is applied when needed for the short format.
