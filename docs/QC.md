# Quality control

Stage 10 writes `qc.json` and `qc.md`. Each check includes a severity, measured values and a message. Any error makes the report fail and stops the job before review; warnings continue. A deliberate static scene or missing optional sound asset can produce a warning that a human accepts.

The checks cover H.264/yuv420p dimensions and frame rate, AAC stereo sample rate, video duration against the narration timeline and configured limits, integrated loudness and true peak, narrator silence, black frames, frozen frames, first-frame variation, first-word timing, every scene still, and earlier voice/visual/render warnings. Duration differences up to 0.1 seconds pass, up to 0.25 warn, and larger differences fail. Loudness uses the final ebur128 Summary, with tolerance and failure thresholds from `qc.*`; excessive true peak warns.

When enabled, auto gain fix measures the finished file, computes `target - measured` dB, rebuilds the audio once with that correction before loudnorm, muxes again and measures again. The report records both measurements and whether correction ran. This modifies only the current render's audio outputs; pipeline fingerprints refresh before committing QC. Silent fake narration skips loudness measurement, and hosts without a usable fake renderer produce an explicit skipped-media warning.

`covers/cover_1.jpg` is just after the first headline appears; cover 2 is the middle of scene 2 and cover 3 the last scene's midpoint. `review_frames/frame_01.jpg` through `frame_08.jpg` are evenly spaced and 540 pixels wide. `review_sheet.jpg` combines them with timestamps. Covers retain full video size. Use `python run.py jobs show JOB --stage qc` to read the report.
