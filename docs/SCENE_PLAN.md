# Script and scene plan contract

## config/motion_vocab.json

Part 7 and Part 8 MUST implement every value in this file. Adding a value here without implementing it is a bug.

This committed, user-editable file is the single source of truth for motion, composition and sound names. `python run.py vocab show` displays it. `load_vocab()` validates its keys and nonempty, unique lowercase names. `build_scene_plan_schema(vocab)` injects its enums into scene_plan.base.json freshly, so validators and prompts use the same vocabulary.

| Vocabulary list | Allowed values |
| --- | --- |
| layouts | `full_image`, `image_with_text_stack`, `text_only`, `split` |
| visual_sources | `key_frame_restyle`, `generated_background`, `map_style`, `ui_style`, `abstract_background` |
| depth_hints | `foreground_subject`, `landscape`, `ui_panel`, `flat` |
| reference_strengths | `low`, `medium` |
| camera_moves | `push_in`, `pull_out`, `orbit`, `parallax_drift`, `static` |
| camera_focus | `center`, `left`, `right`, `top`, `bottom`, `subject` |
| text_roles | `headline`, `keyword`, `number`, `subtitle` |
| text_enter | `fly_in`, `rise`, `drop`, `tilt_in`, `scale_pop`, `fade` |
| text_exit | `fly_out`, `sink`, `tilt_out`, `scale_out`, `fade` |
| transitions | `depth_wipe`, `cut`, `fade`, `whip` |
| sfx | `none`, `whoosh`, `hit`, `ding`, `riser` |
| music_moods | `calm`, `energetic`, `tense`, `upbeat`, `none` |

## Sources of truth and hand editing

**script.json is the source of truth.** script.txt and script.md are derived views. Editing script.txt by hand does not change narration: `script check` and pipeline resume regenerate it from JSON. Edit beat text in script.json instead, then run `python run.py script check JOB_ID`.

scene_plan.json is also owner-editable. A later stage reads its current JSON; output file content hashes invalidate downstream cached results after edits. Hand edits retain the current version number; generated reruns create a new version and preserve all old folders. `jobs resume JOB_ID --from-stage voice` continues after validated script/scene edits; actual real voice implementation is reserved for Part 5. `jobs resume JOB_ID --up-to scene_plan` is available for the Part 4 bounded acceptance flow.

## script.json fields

The model supplies the first three fields. The writer computes the remaining metadata from the spoken beats; computed metadata is removed before revalidating the model schema.

| Name | Type and allowed values | Reader |
| --- | --- | --- |
| title_idea | string; prompt requests under 70 characters | Owner review, Part 10 packaging |
| hook_alternatives | list of three alternative spoken hook strings; prompt applies hook rules | Owner review, Part 9 feedback/redo, Part 10 packaging |
| beats | ordered list: one hook, configured three to five tips, one closer | Parts 5, 7-9 |
| beats[].id | unique nonempty string | Part 5 timing alignment; Parts 7-9 scene mapping |
| beats[].kind | hook, tip, closer | Part 5 narration organization; Parts 7-9 layouts |
| beats[].text | plain speakable English; no emoji, links, hashtags, markup or unspoken symbols | Part 5 narration |
| beats[].claim_ids | list of usable claim IDs; every tip needs at least one, every ID must exist | Audit/review and Part 9 redo |
| beats[].emphasis_words | at most three strings, present in that beat without case sensitivity | Parts 6-8 visual emphasis |
| hook | string; exactly the opening beat text | Owner review and Part 10 packaging |
| word_count | integer; sum of spoken word counts | Review and duration checks |
| est_seconds | number; word_count / script.words_per_second | Advisory planning and review only |
| beat_word_counts | object mapping each beat ID to its integer word count | Part 5 alignment and planning |
| fake | boolean computed by the writer; identifies the offline fixture profile | Validation/debugging only |

Production word target is round(video.target_seconds * script.words_per_second); the inclusive integer range uses ceil(target*(1-tolerance)) through floor(target*(1+tolerance)). Estimated total seconds must also fit video.max_seconds. Originality checks reject a shared five-word run with the default max_shared_run=4, including runs across script beat boundaries; caption and transcript are checked separately. Neither source text is sent to the script model.

The specification's approximately 45-word fake example conflicts with its real 45-second target (117 words at default pacing). The hand-written fixture has 44 words and uses a fake-only 17-second validation target. Its five beats/scenes pass the same validators. Real defaults and real word targets remain unchanged; the computed fake marker lets script check apply the same fixture profile when the stored job snapshot originally selected real providers.

## scene_plan.json fields

| Name | Type and allowed values | Reader |
| --- | --- | --- |
| music_mood | string from music_moods | Part 9 audio mix/render |
| scenes | ordered list within scene_plan.min_scenes..max_scenes | Parts 5-9 |
| scenes[].id | unique nonempty string | Parts 6-9 assets and render tracking |
| scenes[].beat_ids | consecutive script IDs; every beat occurs exactly once in script order; first scene includes hook | Part 5 timing alignment and Parts 7-9 rendering |
| scenes[].layout | string from layouts | Parts 7-8 composition engine |
| scenes[].visual.source | string from visual_sources | Part 6 visual generation |
| scenes[].visual.key_frame_id | an actually extracted reference ID for key_frame_restyle; empty for all other sources; no reuse | Part 6 restyling only |
| scenes[].visual.image_prompt | fresh composition description, at least eight words; no configured banned terms, quote marks or requests to render writing | Part 6 image generation |
| scenes[].visual.depth_hint | string from depth_hints | Parts 6-8 depth decomposition and motion |
| scenes[].visual.reference_strength | low or medium from reference_strengths | Part 6 redraw guidance |
| scenes[].camera.move | string from camera_moves | Parts 7-8 camera animation |
| scenes[].camera.intensity | finite number in 0..1; out-of-range values are clipped with a warning | Parts 7-8 motion amplitude |
| scenes[].camera.focus | string from camera_focus | Parts 7-8 framing |
| scenes[].text_stack | zero to max_text_items short keyword/number items; required for text_only and image_with_text_stack | Parts 7-8 3D text |
| text_stack[].text | one to max_text_words narration keywords/numbers, not a complete sentence | Parts 7-8 text objects |
| text_stack[].role | string from text_roles; first scene includes a headline made from hook words | Parts 7-8 typography |
| text_stack[].emphasis | boolean; at most one emphasized item per scene | Parts 7-8 emphasis |
| text_stack[].depth_layer | unique integer 0..3 within the scene; zero is closest | Parts 7-8 3D placement |
| text_stack[].enter | string from text_enter | Parts 7-8 entrance animation |
| text_stack[].exit | string from text_exit | Parts 7-8 exit animation |
| scenes[].transition_out | string from transitions | Parts 7-8 transitions |
| scenes[].sfx | string from sfx | Part 9 audio mix |
| scenes[].word_count | computed integer from the covered beats | Planning and review |
| scenes[].est_seconds | computed number, word_count / words_per_second; between min_scene_sec and max_scene_sec | Advisory planning only |
| scenes[].beat_texts | computed ordered list of covered narration strings | Parts 5 and 7-9 alignment/debugging |
| fake | computed boolean identifying fixture output | Debugging/validation only |

Camera repetition beyond two scenes, transition repetition beyond three scenes and fewer than three distinct camera moves generate warnings, not failures. Scene lengths cannot be repaired by splitting beats: beats are indivisible in this contract. If a spoken beat is too long for max_scene_sec, rewrite the script through owner feedback before replanning; scene validation must not silently change narration.

Code checks the objective lexical constraints on image prompts and screen text. Whether an image composition is original, whether a fact is well supported, and whether keywords are the most important ones still require model instructions and human review. A prompt requesting a negated banned term is still rejected because the configured rule forbids containing the term at all.

## Fact check artifacts

factcheck.json retains the raw structured verification reply: could_search, checked entries with claim_id/verdict/note/source_urls, and extra_context. claims_usable.json holds only allowed id, claim, type, time_s, unverified and source_urls values; eligibility is decided in code. factcheck.md lists CONFIRMED, UNVERIFIED and DROPPED entries. A blocked risk flag or too few usable claims cancels the job without throwing an exception. Unavailable search cannot produce independently confirmed claims.

## Owner notes and redo inputs

Read fresh at every execution:

- `data/jobs/JOB_ID/notes.txt`: instructions for this video.
- `data/jobs/JOB_ID/redo/script.txt`: feedback for script regeneration.
- `data/jobs/JOB_ID/redo/scene_plan.txt`: feedback for scene regeneration.

Missing files become empty strings. Their contents participate in the appropriate stage input hash. If redo/script.txt exists, the script prompt also receives the current previous JSON narration. The redo CLI remains reserved for Part 9; manually supplying these owner files already works in Part 4.

## Promises to later parts

- **Part 5:** voice reads synchronized script.txt plus beat IDs and returns word timings. Scene timing is derived from those actual voice timings, never from est_seconds.
- **Part 6:** images come only from visual.image_prompt. Key frames are references for a new composition; source footage, audio and frames never appear as-is in the final output.
- **Parts 7-8:** implement every value in config/motion_vocab.json. Unsupported vocabulary values are bugs rather than silently falling back.
- **Part 9:** redo writes redo/STAGE.txt and reruns from that stage, preserving prior versions.

No Part 4 stage creates audio, images or video. Part 1's remaining fake stages still support the full offline review-gate acceptance flow; they are not real Part 5-10 implementations.

## Part 5 actual audio timeline

The Part 5 voice stage reads synchronized script.txt/beat IDs and the authoritative script.json narration. It writes mono 16-bit narration.wav at config.tts.sample_rate, trimmed per-beat WAVs, words.json, timeline.json, voice.json and voice.md. Edge provides word boundaries in 100 ns units; the adapter converts them to integer milliseconds. Missing/poor boundaries can use configured Whisper word timestamps or explicit estimated timing warnings.

| timeline.json field | Type / meaning | Later reader |
| --- | --- | --- |
| duration_ms | integer actual narration duration, including lead-in, gaps and tail | Parts 6-9 |
| sample_rate | integer WAV samples per second | Part 9 mixing |
| beats | ordered beat interval objects | Parts 6-9 alignment |
| beats[].id | script beat ID | Parts 7-8 narration/text mapping |
| beats[].start_ms | integer clip offset after lead-in and preceding gap | Parts 7-8 |
| beats[].end_ms | integer trimmed clip end | Parts 7-8 |
| scenes | ordered, contiguous visual intervals | Parts 6-9 |
| scenes[].id | scene-plan ID | Parts 6-9 |
| scenes[].start_ms | first scene zero; later starts use first beat offset minus half the preceding gap | Parts 6-8 |
| scenes[].end_ms | next scene start, or narration end for the last scene | Parts 6-9 |
| scenes[].beat_ids | original scene beat membership | Parts 7-8 |

| words.json item | Type / meaning | Later reader |
| --- | --- | --- |
| word | original script token, including its punctuation | Part 8 captions and 3D text |
| start_ms | integer global narration start; strictly before end | Parts 7-8 |
| end_ms | integer global narration end | Parts 7-8 |
| beat_id | owning script beat | Part 8 emphasis/alignment |
| scene_id | owning scene from beat membership | Parts 7-8 |
| emphasis | boolean, normalized equality with an emphasis word | Part 8 |

voice.json records provider, effective voice/rate/pitch/volume, an align_method map (provider, whisper or estimated) and cache_hits. voice.md reports actual total duration and each beat's timing/text. Estimated words explicitly produce a warning; do not mistake that case for measured exact boundaries.

Every scene must meet the actual minimum duration. Up to 400 ms can be borrowed from an adjacent scene with enough slack; a last short scene borrows from its predecessor. An impossible minimum fails validation rather than creating gaps/overlap or silently stretching audio. The actual total duration must fit video.max_seconds; short/long-versus-target warnings remain advisory.

A hand-edited words.json or timeline.json is allowed. Render stages read those files directly and their content hashes invalidate consumers; editing them must not be silently replaced with est_seconds. Part 6 uses scene start/end only for pacing. Part 7 uses timeline.json for scene durations. Part 8 uses words.json for word-by-word captions and 3D text timing. Part 9 mixes narration.wav with music and sound effects. None of those later implementations is built in Part 5.

Owner-script mode has no source-fact/originality requirement and may produce fewer scenes for short input. scene_plan.md receives owner_script_present=yes and the explicit instruction to preserve the owner's wording and beat order. See INPUTS.md for profile, notes, owner-file and owner-script controls.

## Part 6 visuals manifest

`08_visuals/vN/visuals.json` is the source of truth for later visuals. Its `format` is the first configured video format and `size` is `[width,height]` in final pixels. `scenes` preserves the scene-plan order. Each scene has these fields:

| Field | Meaning |
| --- | --- |
| scene_id | Unchanged scene-plan identifier. |
| kind | background, restyle or generated. |
| image | Final-size RGB image.png path relative to this visuals version. |
| depth | Near-white, far-black 8-bit grayscale PNG path, or null. |
| fg / bg | Foreground RGBA and inpainted RGB background paths, or null. |
| prompt / negative | Exact composed generation and exclusion text. |
| seed | Recorded seed, including random seeds, or null for an owner background. Codex chooses its own image sampling; the requested seed identifies the cache entry. |
| model | codex-default for Codex, configured local model for Diffusers, or null for backgrounds. No Codex image model flag is sent. |
| strength | Numeric Diffusers reference strength, or null for Codex/text/background. |
| attempts | Number of raw generation/cache attempts for this scene, including text fallback. |
| dhash_distance | Last reference comparison distance, or null. |
| fallback_text_only | Whether all restyle attempts failed the similarity threshold. |
| cached | Whether the accepted raw image was reused from the image cache. |
| background_video | Relative path under assets/backgrounds for a video background, or null. |
| warnings | Per-scene fallback/layer/depth notices. |
| fg_area | Foreground mask area fraction, when extraction was attempted. |

`music` is null or `{file,sha256,mood,volume_db}`; `sfx` is a list of `{scene_id,file,sha256,volume_db}`. Both audio file paths are relative to assets/. Music selection is deterministic per job among matching moods; no matching file means silence with a warning. The voice timeline duration is reported in visuals.md as the eventual music length reference; this part does not trim, loop or mix audio.

Part 7 uses scenes/SCENE_ID/image.png as the scene picture, depth.png as the displacement map for parallax, fg.png/bg.png as separate layers when present, and background_video when present. Part 9 mixes music and SFX using the recorded files and volume_db. Part 6 does not implement those consumers. No depth or layers are produced for owner backgrounds, flat or ui_panel hints; landscape requests depth, and foreground_subject requests depth plus optional layers.

Owners may hand-replace the pointed-to image at the same final size. The result-file hashes make changed files visible to later stage inputs. `sheet.jpg` previews four scenes per row; `visuals.md` summarizes the chosen modes, prompts, similarity and warnings.

## Part 7 render_manifest.json

The render version stores render_manifest.json at its root. It is passed directly as Remotion props and validated against guideforge/schemas/render_manifest.json before use. Validation failures name their field path.

| Root field | Meaning |
| --- | --- |
| job_id | Source job id, or motion_demo for a synthetic demo. |
| fps | Composition frames per second. |
| width / height | Full composition pixel dimensions. A render/preview scale affects output pixels without changing these values. |
| duration_frames | Rounded narration duration in frames. |
| format | Configured vertical or landscape format. |
| style | Active colors, fonts, captions, text3d, camera, transitions and motion with built-in defaults merged. |
| style.motion.depth_segments | render.depth_segments forwarded to browser geometry. |
| style.background.active | Optional public-relative split backdrop file. |
| scenes | Ordered scene descriptions below. |

| Scene field | Meaning |
| --- | --- |
| id | Original scene-plan identifier. |
| start_f / end_f | Nominal contiguous composition frame interval; end_f equals the next start_f. |
| in_overlap_f / out_overlap_f | Extended incoming/outgoing sequence windows, capped at 40 percent of either neighbor's duration and never starting before zero. |
| kind | background, restyle or generated, from visuals.json. |
| layout | full_image, image_with_text_stack, text_only or split. |
| depth_hint | The validated scene-plan depth hint. |
| image / depth / fg / bg / shadow | Public-relative forward-slash paths; optional entries are null. |
| background_video | Optional public-relative copied video. |
| camera.move / intensity / focus | Requested scene camera settings. The no-edges limiter may reduce effective intensity at render time. |
| camera.subject_center | Foreground alpha centroid normalized to [0,1], or [0.5,0.5] without a subject. |
| transition_in.type / frames | Previous scene's outgoing transition, with the capped incoming frame count. The first scene uses cut/0. |
| text_stack | Unmodified Part 4 scene text plan, reserved for Part 8. |
| words | This scene's words from words.json, retaining millisecond fields and adding absolute composition start_f/end_f. |
| beat_ids | Ordered source narration beat ids. |

The copied public layout is scenes/SCENE_ID/image.png, depth.png, fg.png, bg.png and shadow.png, plus backgrounds/FILE for owner videos or split backdrops. Shadows use the foreground alpha blurred in Python, with black RGB; runtime opacity comes from motion.shadow.opacity. Files are copied rather than symlinked. Images and depth must finish loading before the 3D canvas mounts; this prevents the headless renderer from capturing a canvas before its textures are drawn.

Part 8 fills TextSlot3D/TextSlot2D using words.json frame times and the Z map documented in docs/MOTION.md. Part 9 adds mixed audio on top of video_noaudio.mp4; Remotion renders muted in this part. The public directory is temporary by default, but the manifest, stills, render sheet and verified silent MP4 remain. Previews and explicit renders rebuild their public copies.

## Part 8 manifest text fields

The root `fonts` object maps `heading` and `body` to resolved copied public paths such as fonts/default_heading.woff. The same paths are supplied in runtime style.fonts for the existing scene slot; source style/visual.json continues to contain file names or empty default selections. Font files are copied into public/fonts, never symlinked. style.captions and style.text3d are merged with the Part 8 defaults even when an older profile omits the new keys.

Root `words` contains every video word in original order: `{word,start_f,end_f,emphasis,scene_id,beat_id}`. Frames are absolute composition times derived from words.json. Scene `words` remains available for scene text scheduling; the single global caption layer uses root words so scene transitions do not duplicate captions.

Every text_stack item retains the scene-plan fields and gains absolute `appear_f` and `exit_start_f`. Matching uses the first matching spoken token and at least half the tokens in a consecutive window for a multiword item. Appear time is three frames before that word, bounded by scene start+2 and the available entrance duration; unmatched items stagger by eight frames. The first scene's headline starts at scene start+2. Exit starts at scene end minus the configured exit duration unless there is insufficient hold time, when the next scene covers it instead.

Render warnings include missing glyphs and text fallback events. On the first text-related failure, style.captions.style becomes flat in the effective manifest; on the second, style.text3d.flat becomes true for flat stack items as well. These are bounded diagnostic fallback settings, not edits to the owner's source style. Stage 09 version 2 stores those warnings in render.json/render.md and its stills already include text and captions.

Part 9 adds audio on top of video_noaudio.mp4. Text stacks and word captions are already in the picture and must not be composited a second time by the audio stage.

## Part 9 promises to Part 10

After successful stage 10, the render version contains `final.mp4`, and the QC version contains `covers/`, `review_frames/`, `review_sheet.jpg` and `qc.json`. Part 10 packaging will look at `review_sheet.jpg` together with the transcript. The Telegram bot will call `redo.apply_feedback`, the direct redo functions, `feedback.add_feedback_rule` and `stylefrom.stylefrom` directly. Human approval remains required before export or publishing.
