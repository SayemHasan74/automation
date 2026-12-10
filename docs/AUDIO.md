# Audio and final video

Stage 09 keeps the silent H.264 video and builds a separate 16-bit stereo `mix.wav`. It then copies the video stream into `final.mp4` with AAC audio, the configured sample rate and bitrate, and faststart metadata. The final file is the `video` output consumed by export and the later review bot.

The filter graph duplicates mono narration with `pan=stereo|c0=c0|c1=c0`, then splits it into the audible voice and the compressor sidechain. Music loops, converts to stereo, trims to the exact video duration, applies `visuals.json` music `volume_db`, and fades in and out. The fade-out starts at `duration - fade_out_duration`; short clips cap each fade to the clip length.

Music enters `sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400:makeup=1:level_sc=...`. The sidechain level is calibrated from narration mean RMS: `level_sc = 0.05 / RMS * 10^(abs(duck_db)/(20*(1-1/8)))`, bounded to ffmpeg's supported range. At typical speaking level this produces about the configured 14 dB reduction; pauses recover to the music's configured base volume. Narration remains at 0 dB before final normalization. Compressor attack, release and instantaneous speech amplitude mean the reduction is approximate.

Each available SFX converts to stereo, applies its own `volume_db`, and delays both channels by its scene's `timeline.json` start using `adelay=start_ms|start_ms`. Missing SFX files are skipped. All audible inputs join `amix=inputs=N:normalize=0`, followed by `apad,atrim=duration=D,volume=correction_db,loudnorm=I=target_lufs:TP=true_peak:LRA=11`. Loudnorm is the last audio filter; output conversion writes stereo PCM at `audio.sample_rate`.

Edit `music.volume_db` or `sfx.volume_db` in config before creating a job; asset selection writes those gains into `visuals.json`. An owner may also edit the current `visuals.json` and resume from render. `audio.*` controls normalization, fades, ducking and encoding. QC can rebuild the mix once with a correction before loudnorm and mux again without rendering pictures.

Silent pictures are cached by manifest bytes, the content hashes of all `remotion/src` files, and `package-lock.json`. The manifest includes copied asset content hashes and render scale, so image/font edits and preview sizes cannot collide. Audio-only mix changes reuse the cached silent video; narration timing changes that alter captions correctly produce a different manifest.
