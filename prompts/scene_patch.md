TASK: scene_plan (patch one scene)
Change ONLY scene {{scene_id}} of this video plan according to the owner's instruction. Keep its id and beat_ids exactly. Use only the allowed vocabulary. Return the complete replacement scene object as JSON.
Current scene: {{scene_json}}
Allowed vocabulary: {{vocab_json}}
Image look: {{image_style_look}}. Image must avoid: {{image_style_avoid}}.
Owner instruction: {{instruction}}
Reply with JSON only.
