# Voice-first refinement protocol (V3)

Do not work on lip-sync or body animation until the Hindi acting quality is accepted. Generate, independently screen, diagnose, refine, verify on held-out dialogue, and keep a reproducible record. The target is 90% perceived naturalness/acting quality in a real listening assessment, not a derived number from ASR or pitch statistics. Do not label an automated pass as human approval. Preserve previous voice files until a better voice is verified.

This experiment holds Veena's native Kavya voice fixed (character continuity), makes punctuation-only phrasing changes, and uses two bounded decoding temperatures/seeds. The same lexical text is required. Use one model load, one independent Hindi ASR load, max ten attempts for six dialogues. Select a second take only if the first fails the engineering gates. Four development lines and two unseen lines test generalization. No paid service, private reference audio, voice cloning, pitch shifting, time stretching, or external compression. Preserve natural internal silence. Standard CPU runner. Keep automatic report and audio artifacts separate from production.

The engineering gates are approximate safeguards for intelligibility, audio integrity, pitch movement, smooth transitions and dynamics, not calibrated emotion scores. A listener must review warmth, timing, pronunciation, naturalness, and emotional fit before approval.

The earlier Veena Q8 test had comparatively smooth pitch but some flat lines and worse automatic transcription than Svara Q4; the objective here is to improve jointly, not change voices at random.
