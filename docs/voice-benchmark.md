# Hindi recognition benchmark — 19 Dec 2026

Four identical original dialogue lines per model. Each decoder was given audio only; no target transcript or dialogue prompt. All 16 outputs from each decoder were in Devanagari. CER is mean per-clip character edit rate, with punctuation/spacing excluded (diacritics retained). WER is mean per-clip word edit rate.

| Engine | Whisper Turbo CER | Hindi CTC CER | Whisper Turbo WER | Hindi CTC WER |
|---|---:|---:|---:|---:|
| espeak | 31.04% | 55.19% | 74.53% | 90.00% |
| vachik | 3.47% | 12.50% | 11.63% | 35.39% |
| chatterbox | 10.48% | 22.27% | 23.77% | 64.61% |
| svara | 4.25% | 21.73% | 17.18% | 51.91% |

Run evidence: [Whisper Turbo](https://github.com/Aspmodders1/Living-Watercolor-Cloud/actions/runs/50461586047), [Hindi CTC](https://github.com/Aspmodders1/Living-Watercolor-Cloud/actions/runs/50461727548). First CTC attempt was blocked by the gated AI4Bharat model; the successful independent run used the publicly accessible harshit345/xlsr-53-wav2vec-hi (Apache-2.0). The two decoders substantially disagree. These are not human pronunciation error rates and are not emotion scores. Vachik ranked first in both recognition checks; Svara is the provisional creative candidate because it supports distinct Hindi speakers and emotion tags. No subjective listening approval is claimed.

## Recognition excerpts (generated from our original dialogue)

### whisper
- **espeak/01-joy**: आरे, ढमाराए, मोगे ढमारा ही जालता (56.25% CER)
- **espeak/02-grief**: मुए लगाता, तो मम कभी मापस नही आओगे (27.59% CER)
- **espeak/03-fear**: रुटो, ये आमाज, यंगल के अंगर से आरही है (17.24% CER)
- **espeak/04-reassurance**: ररोमत, मैं यही हू, भूम्हारी साथ (23.08% CER)
- **vachik/01-joy**: अरे, तुम आ गए, मुझे तुम्हारा ही इंतजार था. (3.12% CER)
- **vachik/02-grief**: मुझे लगा था, तुम अब कभी वापस नहीं आऊगे. (3.45% CER)
- **vachik/03-fear**: रुको ये आवाज जंगल के अंदर से आ रही है. (3.45% CER)
- **vachik/04-reassurance**: डरो मत मैं यही हूँ तुम्हारे साथ (3.85% CER)
- **chatterbox/01-joy**: अरे, तुम आ गए, मुझे तुम्हारा ही इंतिजार था. (6.25% CER)
- **chatterbox/02-grief**: मुझे लगा था तुम अग कभी वापस नहीं आओगे। (3.45% CER)
- **chatterbox/03-fear**: रुको, ये आवाज जन्दल्टे अंदर से आ रही है (20.69% CER)
- **chatterbox/04-reassurance**: दरूमत मैं यही हूँ तुम्हारे साथ. (11.54% CER)
- **svara/01-joy**: अरे तुमा गए, मुझे तुम्हारा ही इंतजार था। (6.25% CER)
- **svara/02-grief**: मुझे लदा था, तुम अब कभी वापस नहीं आओगे. (3.45% CER)
- **svara/03-fear**: रुको ये आवाज जंगल के अंदर से आ रही है (3.45% CER)
- **svara/04-reassurance**: डरो मत, मैं यही हूँ, तुम्हारे साथ (3.85% CER)

### ctc
- **espeak/01-joy**: सागेतोमा ्ो एक मु ये थुम हागा हीरीथ ला रथा (53.12% CER)
- **espeak/02-grief**: मुगे लदा था तूमहम क्याम िमाँ परोसनरना औ गए (68.97% CER)
- **espeak/03-fear**: ुलू टोयलआ माज़ जंडल के बन्दोर से आ रखली है (44.83% CER)
- **espeak/04-reassurance**: राटो मथ मैर ्यारें पू टुम हागे साथ (53.85% CER)
- **vachik/01-joy**: अरे तुम आप गए मुझे तुम्हारा ही इनत ज़ार था (6.25% CER)
- **vachik/02-grief**: मुझे लगा था तुम अब कभी भापस नहीं आओगे (3.45% CER)
- **vachik/03-fear**: भरुको यह आवाज़ जंगल के अन्दर से आक रही है (17.24% CER)
- **vachik/04-reassurance**: डरो मत मैं यहई हो तुम्हार सात (23.08% CER)
- **chatterbox/01-joy**: अरे तुम्हा गय मुझे तुमहा र हीं इंत जार था (25.00% CER)
- **chatterbox/02-grief**: मुझे लगाथा तुम्हाक कभी भापत नहीं आहोगे (27.59% CER)
- **chatterbox/03-fear**: रुको यह आवाज़ जं्दल की अ्दर से आर ही है (17.24% CER)
- **chatterbox/04-reassurance**: डरु मट मैं यहीं हूँ तमारे साथ (19.23% CER)
- **svara/01-joy**: पअरी तुमहा गयए मुझे तुमहारहीं नथशार था (34.38% CER)
- **svara/02-grief**: मुझे लदा था तुम अप करपी भापस नहीं आोगे (20.69% CER)
- **svara/03-fear**: फुर को यह आवाज़ जंगल के अन्दर से ा रहीं है (24.14% CER)
- **svara/04-reassurance**: डड़ो मत मैं यहीं हूँ तुम्हारे साथ (7.69% CER)
