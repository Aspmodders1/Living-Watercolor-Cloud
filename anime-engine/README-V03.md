# Hybrid Anime Engine V0.3: Lost Lantern

Original 60-second Hindi episode using the repository's existing lost-lantern voice pack. The engine renders Blender 3D environments per shot and original illustrated articulated characters per frame, with body-action presets, eye/eyebrow acting, mouth visemes, lantern/firefly effects and Hindi subtitles. It needs no image/video generation API. This is a stylized procedural anime prototype rather than full professional hand-drawn animation.

## Full episode — local or owned render machine
Install Blender, FFmpeg, numpy, Pillow (with Devanagari shaping), and Noto Sans Devanagari. From repository root:

```sh
mkdir -p episode-output
python3 anime-engine/episode_lip.py --out episode-output/lips.json
python3 anime-engine/episode_audio.py --out episode-output/audio.wav
blender -b -t 4 --python-exit-code 1 --python anime-engine/render_episode.py -- --lips episode-output/lips.json --audio episode-output/audio.wav --out episode-output/lost-lantern.mp4 --width 540 --fps 24 --plates episode-output/plates
ffmpeg -v error -i episode-output/lost-lantern.mp4 -f null -
```

The exact voice clock and all file hashes are verified before processing. Five of the eleven speech cues have matching cached acoustic alignment; six use approximate transcript-based visemes aligned to audio activity. No synthetic voice is newly generated. Arbitrary new Hindi dialogue requires a corresponding recorded or TTS voice pack and alignment.

The 60-second renderer is specific to this episode, and general story-to-animation planning remains separate. The GitHub-hosted workflow performs only bounded six-second development QA. Gemini is optional and only plans story shots; the live check executes once only when a repository secret GEMINI_API_KEY and explicitly selected free-tier ANIME_GEMINI_MODEL variable are both configured. No free quota is guaranteed. No automatic paid fallback.
