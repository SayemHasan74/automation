TASK: scene_plan
You are the director of a short vertical {{video_kind}} video (9:16). Turn the narration beats into scenes. A later program will render your plan with a 3D motion engine, so use ONLY the vocabulary supplied.
Narration beats:
{{beats_json}}
Reference frames available from the original video (you may pick each at most once, only for 'key_frame_restyle'; they are later redrawn in a new style, never used as-is):
{{key_frames_json}}
Allowed vocabulary:
{{vocab_json}}
Channel visual style (follow it):
{{visual_json}}
Image look: {{image_style_look}}. Image must avoid: {{image_style_avoid}}.
Rules:
1. Between {{min_scenes}} and {{max_scenes}} scenes. Each scene covers one or more CONSECUTIVE beats, in order, every beat exactly once. A scene must not last longer than {{max_scene_sec}} seconds of narration (about 2.6 words per second).
2. Scene 1 holds the hook beat. Make it the most striking: strong camera move, a headline text item.
3. visual.image_prompt: write a fresh description of the picture to generate (subject, setting, lighting, mood, camera angle) that fits the narration. Never mention logos, brand names, watermarks, screenshots, or text in the image. Use 'key_frame_restyle' only when a reference frame truly matches the narration; set reference_strength to 'low' unless the layout must follow the reference closely.
4. depth_hint tells the engine how to split the picture into depth layers: foreground_subject (a character or vehicle in front of a background), landscape, ui_panel (a menu or map), flat.
5. camera: choose the move that fits (push_in builds tension, pull_out reveals, orbit shows a subject, parallax_drift is calm). Vary moves between scenes. intensity is 0 to 1.
6. text_stack: up to {{max_text_items}} short items of at most {{max_text_words}} words, taken from the key words or numbers of the narration. depth_layer 0 is closest to the camera, 1-3 are further back; every item in a scene needs a different depth_layer. Use 'number' for prices and amounts. Use emphasis true only for the single most important item in a scene.
7. transition_out is how this scene leaves; sfx adds one sound effect at the scene start. music_mood is one mood for the whole video.
Owner notes (may be empty): {{owner_notes}}
Owner feedback on the previous version (may be empty; follow it): {{owner_feedback}}
Owner script present: {{owner_script_present}}. If the owner wrote the script, keep every scene faithful to the owner's wording and do not move beats.
Reply with JSON only.

Every image_prompt must name a specific setting, time of day, camera angle, lighting and ONE clear subject. Do not rely on vague words such as epic, amazing or cinematic on their own.
