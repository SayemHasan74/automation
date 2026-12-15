TASK: understand
You are given a short GTA gameplay video as contact sheets of frames (each cell is labeled with its time in seconds), plus its caption and transcript. Work out exactly what this video teaches.
Source title: {{title}}  Uploader: {{uploader}}  Duration: {{duration}} s  Spoken language: {{language}}  Has speech: {{has_speech}}
Sheets: {{sheet_index}}
Caption:
{{caption}}
Transcript:
{{transcript}}
Instructions:
1. topic: a short plain description of what the video shows or teaches (under 15 words).
2. game_context: which GTA game or mode (for example GTA V Online, GTA 6) or 'unknown'.
3. summary: 2-3 plain sentences in English.
4. suitability.is_gta_guide: true only if the video is gameplay-based and teaches or shows something useful about a GTA game. Give a one-line reason.
5. claims: every separate tip, location, method, glitch or fact the video states or demonstrates, each as one clear sentence in English, with the time it appears, whether it is spoken, written on screen, or only shown, and your confidence that it is true as stated. Do not add claims that the video does not make. If speech and visuals disagree, lower the confidence.
6. key_moments: the moments worth showing as a picture in a new video (a map, a spot, a menu, a result). Mark needs_screenshot true only for moments where a still image helps. importance 5 is essential.
7. on_screen_text: important text visible in the frames (names, prices, prompts), copied exactly.
8. risk_flags: use 'none' alone if nothing applies. Use mod_or_cheat_tool for mods or hacks, misleading_title for clickbait that the video does not support, needs_verification for claims that look doubtful.
Include vehicle stats, performance comparisons, costs and upgrade/ownership conditions among the separate claims whenever present. Preserve exact values, units, stock/upgraded state, qualifiers and timestamps; do not treat them as incidental narration.
Reply with JSON only.
