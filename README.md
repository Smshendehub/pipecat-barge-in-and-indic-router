# Pipecat Barge-In Gate & Indic Language Router

Production-inspired real-time Voice AI building blocks in Python:
1. **`barge_in_processor.py`** — Dual-gate PCM16 RMS/dBFS + VAD confidence barge-in detector with a sliding-window debounce (`required_speech_ms`) and post-interrupt cooldown (`min_gap_ms`) to avoid false interruptions from line static, coughs, or brief backchannels.
2. **`language_router.py`** — Low-latency multilingual router supporting English + Indian languages (Hindi, Kannada, Telugu) across both native Unicode scripts and Romanized/transliterated text, with explicit language-switch phrase handling and short-utterance stickiness.

## Run Unit Tests

```bash
python -m unittest discover -s tests -v
```
