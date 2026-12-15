TASK: packaging
You write the posting texts for a finished short vertical {{video_kind}} video. The attached images show the real video (a contact sheet and the cover frame). The narration script is below. Base every claim on the video and the script; never add facts.
Hook (the first spoken line, do not change it): {{hook}}
Script: {{script_text}}
Tips are marked unverified: {{unverified_note}}
Platforms and their limits (obey them): {{platform_specs_json}}
For each enabled platform write: title (YouTube: under the limit, curiosity or clear benefit, no clickbait that the video does not deliver; other platforms: empty string), hook (copy the hook above exactly), caption (the hook on the first line, then 1-2 short lines that add value, then nothing else; no hashtags inside the caption), description (YouTube and Facebook: 2-4 sentences summarising the tips, plain text; other platforms: empty string), keywords (YouTube: 8-15 search keywords without # ; other platforms: empty list), hashtags (the maximum allowed count or fewer, each starting with #, no spaces, relevant and not spammy; always include one broad GTA tag), cover_text (2-4 word thumbnail text), language ('en'). pinned_comment: one short friendly comment for the owner to pin (a question that invites replies). Notes from the owner (may be empty): {{owner_notes}}
Reply with JSON only.
