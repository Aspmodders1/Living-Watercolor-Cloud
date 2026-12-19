# Stage 1: Hindi voice audition (no animation changes)

The user's requested sequence is voice quality first, phoneme/viseme sync second, full-body animation third. V1/V2 are untouched. This isolated lab compares four original Hindi lines: joy, grief, fear and reassurance. It produces raw and equal-loudness WAV clips plus an audition MP3. It has no paid APIs and does not transmit personal recordings, clone real people or require a token. The model weights are fetched at runtime from the official repositories, not committed here.

## Candidates
- **Vachik Bhava Indic 82M full** — official Hindi voices hi_alpha_f and hi_psi_m, native pronunciation and separate character voices. One speaker-level style, not explicit emotion tags. Model: https://huggingface.co/viswamaicoe/vachik-bhava-indic-82M-full (CC-BY-SA-4.0; code: https://pypi.org/project/vachik/). Credits: VISWAM.AI, Swecha, IIIT Hyderabad; upstream Kokoro and data attribution on model card.
- **Chatterbox Multilingual V3** — expressive intensity and pacing parameters; built-in single-voice audition, not a final two-character cast. MIT model/project: https://huggingface.co/ResembleAI/chatterbox and https://github.com/resemble-ai/chatterbox. Built-in watermarking remains enabled.
- **eSpeak NG** — current V2 legacy baseline, not a final candidate.
- Indic Parler-TTS is not silently downloaded from mirrors: its official repository requires accepting model access terms, and Hindi's emotion support is not extensively tested. It is a future option only if the user authorizes access.

## Evaluation and approval
Tech checks: audio length, activity, clipping, level, dynamic range, optional multilingual ASR/CER for intelligibility. An ASR model can be wrong, and its transcript is only a review signal. The audition uses equal loudness, light high-pass filtering and only outer silence removal; no internal pause cutting and no artificial pitch manipulation. Raw outputs are retained. Requested emotion labels are directing intent, not proof of generated performance.

The qualitative listening gate is mandatory: listen to both candidates in the same order, judge native Hindi pronunciation, character consistency, timing, natural emotional transitions, absence of distortions, and emotional believability. No model is automatically called professional; do not enable it as V2 default until accepted. A human voice actor remains the highest-confidence option where neural auditions don't meet artistic requirements. Phoneme alignment is deliberately untouched until voice selection.
