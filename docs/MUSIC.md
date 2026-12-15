# Reusable music

Install a track with `python run.py music add FILE --mood energetic`. The mood remains your choice. When analysis-on-add is enabled, FFmpeg and numpy measure duration, loudness, tempo and energy; a suggested mood is shown in the stored data but never silently applied.

`python run.py music list` shows moods, energy, BPM and duration. `music analyze [FILE]` updates measurements for an installed filename or all installed tracks. `music mood FILE MOOD` explicitly changes a mood. Measurements and mood tags live in `assets/music/index.json`; music files stay in the same folder.

Selection uses the requested mood, prefers matching energy and avoids tracks used in the last three other jobs when possible. The job ID supplies a repeatable choice. A saved choice is stable across resumes; specific-file overrides win. If suitable tracks are exhausted or the mood is missing, a warning explains the fallback. No available track produces a warning rather than silently pretending music was added.

Use `make SOURCE --music FILE_OR_MOOD` for one video. `/music` lists tracks in Telegram and `/music FILE_OR_MOOD` sets the open draft. Redo “different music” advances the choice. Redo “quieter music” or “louder music” changes the gain by three dB within the configured limits; it does not ask a model to interpret volume.

Tempo uses a mono 11025 Hz signal, a short onset envelope and autocorrelation limited to 60–180 BPM. This is a lightweight estimate rather than a promise of beat-perfect analysis. Analysis errors warn without removing a successfully installed asset.
