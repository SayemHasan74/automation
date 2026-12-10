# Style extraction report

Vertical cinematic imagery, warm saturated colours, chunky yellow-and-white captions, and measured cuts beneath brisk narration. Audio mood and camera motion cannot be verified from still frames.

## Measurements

{
  "duration_s": 14.566667,
  "cut_times": [
    6.9,
    11.4
  ],
  "average_shot_seconds": 4.855555666666667,
  "median_shot_seconds": 4.5,
  "cuts_per_minute": 8.237986081510616,
  "palette": [
    "#3C2F2B",
    "#8D4026",
    "#946957",
    "#A68674",
    "#C0A88F"
  ],
  "words_per_minute": 164.7597216302123,
  "loudness": {
    "integrated_lufs": -13.9,
    "true_peak_db": -1.5
  }
}

Music mood: none

## Unsupported effects

- Mirrored caption reflection: Duplicate selected text beneath its baseline, flip it vertically, and fade its opacity downward to create a short reflection.
  To add one of these: tell Codex: 'Add this effect to the Remotion motion library: Duplicate selected text beneath its baseline, flip it vertically, and fade its opacity downward to create a short reflection.' following docs/MOTION.md.

The profile contains measured style settings only; no footage, text or audio from the source video is stored or reused.
Temporary analysis media is held only in the ignored cache until the configured cleanup age.

Use: python run.py make <url> --style tryout
