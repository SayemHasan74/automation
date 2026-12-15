# Owner video requirements — saved for the work after Part 11

These are the owner's corrections to the first car-guide remake. They are saved here so they are not lost. Implement the architect's Part 11 engine work first; this list does not authorize starting the Part 12 dashboard or Part 13 activity-log server.

## Background and composition

- Use the owner's supplied still image as the full vertical canvas background. The current supplied asset is `assets/backgrounds/sunset_palms.png`.
- Put the regenerated game frame in the centre, keeping the source frame's proportions. Do not stretch or crop it into a full-height vertical image.
- Leave the background visibly filling the unused space above and below the game frame, like viewing a landscape game screenshot on a phone.

## Reference-based guide visuals

- Extract the important frames from the source video and regenerate from those actual image references, rather than inventing images from text alone.
- Preserve the specific container, its colour and position, surrounding buildings/landmarks, routes, car, and all details needed to locate and follow the guide.
- The guide must not replace the actual location or vehicle with a random container, car or setting.
- Keep the GTA game appearance. Avoid unrelated Overwatch-like characters and generic stylized imagery.
- Permitted differences are character clothing and small framing/camera-angle changes, provided they do not change or obscure guide-critical details.
- Compare regenerated scenes with their source references before accepting them. Regeneration cannot be assumed to preserve all details automatically.

## Maps

- For guides where the source supplies map views, include four or five distinct source map screenshots from fully zoomed out to fully zoomed in.
- Show these as separate clearly held views, not the original video's continuous zoom animation.
- Preserve the real map, pin and landmarks; do not invent or regenerate geography.
- Flag missing map coverage instead of inventing views that the source does not contain.
- The owner wants this location context in the current car guide and applicable future guides. Ownership/permission requirements for using third-party frames still apply; do not silently claim those frames are owner-owned.

## Captions and headlines

- Use a fixed, readable caption area with one phrase at a time, consistent timing and deliberate animation.
- Keep headlines in a separate fixed area. No overlapping words, captions or headlines, and no random positions or scattered popping text.
- Keep text within safe margins and away from the important guide detail in the game frame.

## Editable controls and workflow

- Make these choices editable through style profiles and per-video instructions, without code edits.
- Profiles should support different kinds of guide or news videos, with reusable instruction sets for each.
- Per-video instructions specify what must remain exact and what may change; guide accuracy is the default priority.
- Respect the selected user-entered Codex model. The owner currently selected GPT-6.1 Terra locally; do not hard-code any model identifier in the application.
- Accept source links as well as downloaded videos. Show output folders and status while the backend works, and stop for human review without publishing.
- Keep replies to the owner short.

## Separation from the current implementation

Part 11 supplies editable topics/profiles, media modes, frame extraction and overrides that later work can use. It does not by itself promise the final composition/caption redesign or automatic exact map sequence above. In particular, Part 11 allows generated map-style scenes and background-always profiles, while the owner requests exact source map views and a visible background surrounding a proportion-preserved game frame. Keep those distinctions explicit when implementing the next corrections; do not replace this owner's requirement with an approximate generated map.

## Car-guide implementation

The car-guide profile now enables source-fidelity controls in visual.json. Analysis records game-viewport bounds and distinct map zoom views; planning requires actual source frame IDs. Gameplay restyles preserve location details and are compared against the source before acceptance. Reference failures no longer fall back to unrelated text-only images for this profile. Maps are copied from source screenshots in zoom order, with incomplete coverage flagged. No owner-ownership flag is inferred for source maps.

The dedicated car-guide renderer contains the gameplay image without cropping, shows sunset_palms.png behind it, and reserves separate fixed headline and caption areas. The profile's guide settings and instructions remain editable. One usable fact remains sufficient; other guide profiles keep their prior behavior. Image fidelity still requires human review, and a rejected variant stops instead of silently substituting a random scene.

## Thrax reference video — editable car-guide presentation

The owner supplied gta6-thrax-bugatti-boone-guide-v2.mp4 as the production reference. Its existing ThraxGuide.tsx source supplied the visual approach: warm cream/peach extruded stacked headlines, per-letter 3D entrances, tropical background with a dark gradient, an animated bordered image card, small scene labels/stamps, and fixed three-word captions. This replaces the simple flat car-guide presentation. It does not authorize copying the reference's car name, game version or unverified claims into other guides.

The new guide.presentation object controls layout, colors, motion and fitting. The reference uses a filled image card, so gameplay fitting defaults to cover with editable focus; contain remains available, and maps always use contain. Ryan at +15% matches the reference's voice settings. Source-based illustration generation now requires visible material/lighting/clothing changes rather than near-copies, while preserving guide-critical locations and the actual vehicle. Matching source views share the generated image. No example car image is substituted for a new guide's actual content.

## Reusable car recipe merged

The supplied reusable workflow is stored in car-guide/style_guide.md, with operational map/render/image settings in visual.json, audience/structure in topic.json, and Ryan +15% in voice.json. Selecting car-guide loads these on every new job; later edits change future jobs. Per-video instructions also reach image generation. Old project paths and chat-only commands were removed from the reusable rules.

The latest supplied recipe permits a real source map zoom and supersedes the earlier discrete-only default. Auto mode uses a suitable muted zoom with a held final view, or smoothly transitions between real source map screenshots when a zoom cannot fit clearly. Discrete remains selectable. Unknown reuse rights and generated/source imagery are recorded in separate media_sources files and included in local exports. A small real FFmpeg map check validates mute/slow/hold behavior without making another complete guide.

## Future car-guide narration, hero and map corrections

Car guides address the viewer directly with source-specific instructions. Observation notes about the player or footage are evidence to rewrite, never spoken commentary; invalid drafts receive the existing repair calls. Containers and other interactions are included only when present in that source.

Select an attractive whole-car source view for the opening, regenerate it faithfully and display it without cropping. Keep real map geography consistent across available zoom levels, retain the closest useful view and hold it at the end. These editable car-guide defaults apply to future jobs; existing videos are not rewritten or rerun by this change.

## Named car introduction and multiple location views

Future car guides open with a short promise to show how to find the source-supported real-life-model-inspired car. Analysis must read the transcript, inspect the car, and record the inspiration as a factual claim; unsupported identities fall back to the GTA name or this car. The actual transcript is also supplied to script generation as evidence.

Reserve up to three distinct useful approach, entrance and interaction screenshots, in addition to the hero and map. Give them separate source-supported narration steps and regenerated scenes; garages, buildings and containers follow the actual source rather than a fixed template. Missing selected views trigger up to three directing repair calls. Existing videos are not remade by this change.

## Flexible map evidence

Prefer three useful map views; one or two are sufficient. Do not reject on view count or a fixed combined hold time. Fit the clearest source screenshots to narration time, preserve location readability, and use a suitable muted source map clip when possible; clip errors fall back to those screenshots. Image review separately checks whether a visible character outfit changed and feeds failed checks back into regeneration.

## No spoken research caveats; keep the supported car name

Car-guide narration must not say unconfirmed, unverified, not independently confirmed, players report or availability may differ. Usable demonstrated steps are direct instructions; unusable claims are omitted, while verification records remain in factcheck/review artifacts. No independent confirmation is invented.

Analysis records vehicle_identity separately from promotional claims. Use the name supported by speech or readable on-screen text in the opening, even for a silent source. A source McLaren label permits McLaren-inspired wording; do not invent a specific model such as Senna if it is absent. Missing known names and spoken research caveats trigger the existing Codex rewrite flow.

## Automatic pipeline repair

Recoverable validation and execution failures must enter a shared Codex diagnosis/retry path, including failures discovered while reusing completed stages. Supply the actual artifacts and exact errors, persist the correction and retry stage, and let the app continue without asking the owner to interpret logs. Preserve unaffected work and explicit image pins. Hard external blockers and exhausted repair/call budgets still require a clear explanation; do not claim arbitrary code or credential problems can always be fixed by a prompt.

## Exact opening for future car guides

Start the hook exactly: Today I'm gonna show you how to find this car. Continue that sentence with the source-supported vehicle name or inspiration. Allow up to 24 hook words so both fit. This replaces the conflicting under-10-word feedback rule and optional presenter openings. Validate the prefix and known name inside the Codex rewrite loop. Existing videos are left untouched by this preference update.

## Named get-a-car opening and full map zoom

The latest opening is Today I'm gonna show you how to get, immediately followed by the source-supported name or named inspiration. This replaces the generic find this car introduction. Prefer a full source-specific walkthrough around 45 seconds, with no forced sub-30-second compression.

Prefer the entire actual continuous map zoom from its real widest start to final clear close location, including enough narration time. Expanded source-map scanning checks a wider neighborhood. If no usable continuous full zoom exists, use up to three real source screenshots; fewer remain sufficient. Other saved car styling stays unchanged.

## Car identity, spoken area, hairstyle and dress

Identify the actual vehicle before scripting using individual source frames, transcript/title evidence and researched visual comparisons. Prefer the supported real-life inspiration in the opening; otherwise use the GTA vehicle name. Say the GTA vehicle name as well when known and mention the supported GTA game. Never substitute a generic colored supercar for an identified vehicle or copy a model name from a style example.

Read the map-area name from the source and speak it in the directions. If no name is readable, say this area and explain source landmarks. Individually inspect map frames and correct the complete map crop rather than showing a narrow slip. Preserve the entire usable source zoom or use readable source screenshots.

Change both the visible hairstyle and everyday outfit. Generation requests and image review each enforce those changes separately and feed concrete corrections into regeneration. These are reusable car-profile requirements, not edits limited to one video.
