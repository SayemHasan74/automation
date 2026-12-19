# Local narration

GuideForge uses Piper VCTK p237 (UK English), with an ONNX model and its matching JSON configuration.

Install dependencies with the platform setup script, then run `python run.py voices prepare` once while online. The model is stored in `data/voice-models/piper-vctk/`. Subsequent synthesis runs locally on CPU.

Use `python run.py voices preview "p237" --text "Hello from GuideForge."` to generate a sample. Set `tts.speed` in configuration to change playback speed.

Piper does not support free-form narrator instructions. Existing style instruction fields remain readable for compatibility. Speech timing is checked with the local transcription model.
