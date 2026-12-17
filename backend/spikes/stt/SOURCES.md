# STT spike: test data sources

Audio is downloaded by `fetch_data.py` into `backend/spikes/inputs/stt/` and is **not committed**. Only this attribution file is.

| Part | Clips | Source | License |
|---|--:|---|---|
| English (US) read speech | 6 | [google/fleurs](https://huggingface.co/datasets/google/fleurs), config `en_us`, split `test` | CC-BY-4.0 |
| Urdu (Pakistan) read speech | 6 | google/fleurs, config `ur_pk`, split `test` | CC-BY-4.0 |
| Hindi read speech | 4 | google/fleurs, config `hi_in`, split `test` | CC-BY-4.0 |
| Hinglish code-switched speech | 8 | [addyo07/noisy-hinglish-asr](https://huggingface.co/datasets/addyo07/noisy-hinglish-asr), split `hinglish_clean` (built from MUCS Hinglish test data) | Apache-2.0 (dataset card label) |
| Real noisy English (meeting) | 4 | addyo07/noisy-hinglish-asr, split `en_real_noisy_chime6` (from CHiME-6) | Apache-2.0 (dataset card label) |
| Street-traffic noise for mixing | 6 mixed clips | [DEMAND](https://zenodo.org/records/1227121) `STRAFFIC_16k.zip`, channel 01 | CC-BY-4.0 |

Noisy clips: the first en_us, ur_pk and hinglish clean clip, each mixed with STRAFFIC noise at 10 dB and 5 dB SNR (fixed RNG seed).

Notes
- FLEURS audio is streamed from the original `data/<config>/audio/test.tar.gz` (first clips only), with references from `test.tsv` (`raw_transcription`). The Hugging Face datasets-server API rejects `en_us` and `hi_in` (scan-size limit), and the parquet files are 300-400 MB.
- The Hinglish references in `hinglish_clean` are written in **Devanagari**, not Roman letters.

Attribution
- FLEURS: Conneau et al., "FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech", 2022.
- DEMAND: Thiemann, Ito, Vincent, "The Diverse Environments Multi-channel Acoustic Noise Database (DEMAND)", 2013.

Measured providers: Groq Whisper (`whisper-large-v3-turbo`, `whisper-large-v3`) and Cloudflare Workers AI Whisper (`@cf/openai/whisper-large-v3-turbo`), on the same clips.
