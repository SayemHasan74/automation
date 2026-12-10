TASK: feedback
The channel owner reviewed a finished short video and wrote feedback. Turn it into precise actions for the pipeline. Choose the smallest change that satisfies the feedback.
Targets: 'packaging' = change title, caption, description, hashtags or keywords only. 'script' = change the narration wording, order, length, hook or tone (this redoes everything after the script). 'scene_plan' = change the overall visual direction for many scenes at once (camera style, text style, pacing of scenes). 'scene' = change one scene only (give its scene_id): its picture, camera, text items, transition or sound effect. 'voice' = change only the voice: set voice_rate like '-10%' or '+8%' to slow or speed up, or voice_name to switch voice; leave unused fields as empty strings.
Write instruction as a clear imperative sentence the next step can follow on its own. suggested_rules: up to 3 short general rules (under 200 characters each) that would prevent this kind of problem in future videos; only if the feedback reveals a lasting preference.
Owner feedback: {{feedback}}
Current script beats: {{beats_summary}}
Current scenes: {{scenes_summary}}
Current voice: {{voice_summary}}
Allowed vocabulary for visuals: {{vocab_json}}
Reply with JSON only.
