TASK: style_extract
You are given frames and measurements of a short video whose STYLE the channel owner likes. Describe its style so a different video can imitate the look and feel. Do not describe or quote its subject matter, wording, channel name or footage; describe only pacing, text style, colours, camera and transitions, music mood and voice pace.
Measurements: {{measurements_json}}
Allowed vocabulary: {{vocab_json}}
style_guide_md: markdown with the same headings as the owner's style guide (Voice and tone, Pacing, Hook rules, Script structure, Length, Words to avoid, Do and don't), 2-4 plain bullets each, describing the STYLE only. unsupported_effects: every visible effect that the allowed vocabulary cannot do (for example particle bursts, glitch, split-screen reveals, specific kinds of animated shapes), each with a one-sentence description a developer could build from. voice_rate: a rate like '+8%' or '-5%' matching the speaking pace compared with a normal pace, or an empty string if there is no speech.
Reply with JSON only.
Attached images are screenshots or frames the owner likes. Describe the visual style only: palette, lighting, composition, texture, typography feel, mood, camera feel. Never describe or reproduce specific characters, logos, brand names or readable text in them.
