# Motion engine

Part 7 creates silent H.264 video_noaudio.mp4 and stills using the Part 6 pictures, Part 5 timeline and current style. Node 20+ is required for real rendering; normal setup installs the exact package-lock.json with npm ci and ensures the headless browser. No 7 GB image model is installed or downloaded by this part.

## Library map

| File / export | Props or input | Implementation |
| --- | --- | --- |
| vocab.ts | config/motion_vocab.json | Shared vocabulary and exhaustive TypeScript unions. |
| easing.ts | progress / frame and fps | Cubic/back easing, clamp and Remotion spring wrapper. |
| zmap.ts | Z constant | Background/foreground/text depth contract. |
| camera.ts | move, progress, intensity, focus, centroid, aspect, FOV | push_in, pull_out, orbit, parallax_drift, static; all six focus values; frustum intersections and amplitude limiter. |
| SceneCanvas.tsx | SceneProps, children3D, picture callback | Real perspective ThreeCanvas and frame-driven camera; exports frustumCorners. Canvas-internal sequences must use layout="none". |
| textures.ts | public path, scene id, aspect | Delayed image/texture loading, cover UVs, bilinear CPU depth samples and disposed plane geometry. |
| Plane.tsx | image/depth paths, geometry size, margin, z, alpha and offset | Shared exact-color unlit plane. |
| DepthScene.tsx | SceneProps | CPU-displaced depth plane for generated/restyled assets without layers. |
| LayeredScene.tsx | SceneProps | Inpainted background, soft shadow and foreground at separate Z positions. |
| FlatScene.tsx | SceneProps | Perspective plane without depth. |
| BackgroundScene.tsx | SceneProps | Owner image/video in 2D using frame-driven push/pull/drift curves; source vocabulary has already been resolved into these pictures by Part 6. |
| LoopingVideo.tsx | path, scene id, fps, CSS style | Delayed metadata and muted OffthreadVideo loop based on the actual source duration. |
| SplitFrame.tsx | style, width/height/fps, sized-child callback | Rounded split canvas over owner backdrop or a 30-percent primary/shadow gradient. |
| Overlays.tsx | motion style and progress | Vignette and optional CSS screen light sweep. |
| Transitions.tsx | type, incoming/outgoing frame windows | cut, fade, depth_wipe, whip; pure transitionStyle and overlap cap helper. |
| TextSlot.tsx | scene, words, fps, style, size | TextStack3D inside ThreeCanvas and a flat fallback slot above the picture. |
| SceneRenderer.tsx | SceneProps | All four layouts and all four depth hints; selects background, layered, depth or flat components from manifest files. |
| Video.tsx | root render manifest | Contiguous nominal scene timing, extended Sequences and layer ordering. |
| Root.tsx / sample.ts / index.ts | manifest props | Composition Video, dynamic metadata and a tiny Studio sample. |

Every motion file is exported through motion/index.ts. Registries map vocabulary keys to implementation functions/components. check-vocab compares missing and extra keys for layouts, sources, depth hints, camera moves, focuses and transitions. Part 8 will extend that check for text entrances/exits.

## Z map contract with Part 8

```ts
const Z = {bg: -0.45, fg: 0.10, text: [0.55, 0.30, -0.05, -0.20]};
```

Text layers 0 and 1 sit in front of the foreground. Text layers 2 and 3 sit between the background and foreground, allowing the subject to cover text. The slot components now render Part 8 scene text, with a DOM slot for the flat fallback. MeshBasicMaterial, SRGB textures and disabled tone mapping preserve image colors; transparent foreground planes do not write depth. Part 8 must preserve transparent/depth ordering when it adds text meshes.

## Camera amplitudes and no exposed edges

The world plane has height 2 and width 2*aspect. At z=1/tan(FOV/2), the camera sees it exactly at z=0. Pure cameraAt uses cubic easing; orbit direction alternates by scene number, subject focus uses the foreground alpha centroid, and static retains its two-percent breathing even at zero intensity.

requiredMargin samples 41 positions and intersects all four frustum corner rays with z=0, Z.bg, Z.fg and displacement-extreme planes. The largest horizontal/vertical excursion determines cover scale with 0.1-percent numerical padding. If it exceeds motion.plane_margin_max, a maximum of 12 bisection steps reduces intensity (including target drift) until it fits. This limiter is visible as [NO-EDGES] in the job log and render.json warnings; it never stretches the picture. Cover UVs handle split aspect changes consistently for color, depth and alpha.

Depth geometry uses render.depth_segments (default 96x170) passed into motion.depth_segments. Depth images are read once into an offscreen canvas, sampled bilinearly, and displaced by (depth-0.5)*depth_strength*intensityFactor. Layered backgrounds use 40 percent of that strength; the separated layers supply the larger parallax effect.

## Transitions and progress output

Nominal scene start/end frames stay contiguous. Incoming overlap is bounded by the start frame and 40 percent of either neighboring scene length. Extended outgoing sequences stay underneath later sequences. The incoming transition finishes at the nominal start; camera progress clamps before/after its normal interval.

The diagonal wipe uses clip-path plus a linear-gradient mask with a 40-pixel feather. Whip translates outgoing/incoming pictures with opposite horizontal motion and blur. Fade changes only incoming opacity. All values are pure functions of the current frame.

The installed CLI's normal informational output uses `Rendered x/y` (also followed by timing details). The parser accepts `Rendered\\s+(\\d+)\\s*/\\s*(\\d+)` and reports each ten-percent bucket. The specified --log=error suppresses those informational lines in actual quiet renders, so GuideForge always reports start/finish and still captures any limiter/errors; unit stubs exercise intermediate progress. GL/WebGL/GPU errors retry once with fallback_gl and add a software-GL warning. Other failures stop with the last stderr lines. Streaming captures UTF-8 pipes independently and kills the complete process tree on timeout.

## Commands

```sh
python run.py motion demo
python run.py motion demo --scene-seconds 2.5 --scale 0.5 --out data/previews/custom_demo.mp4
python run.py preview JOB_ID --scene SCENE_ID
python run.py preview JOB_ID --scene SCENE_ID --frame 30
python run.py preview JOB_ID --seconds 5 --scale 0.5
python run.py render JOB_ID
python run.py render JOB_ID --scale 0.5
python run.py jobs show JOB_ID --stage render
```

Preview needs finished scene_plan, voice and visuals artifacts; no source analysis or generation is rerun. A still is selected by --scene or --frame, otherwise a clip starts at composition frame zero. The demo covers every camera in full_image and split layouts, cycling all transitions and using synthetic depth/layer/flat examples. Public directories use copies, never symlinks, and are deleted after successful output verification by default. Set render.keep_public=true to retain a render's served files; later previews rebuild their own copy.

The video is muted. Part 8 text/captions use TextSlot and the Z map. Part 9 adds music/SFX/narration mixing and the final file on top of video_noaudio.mp4.

## Adding an effect

1. Add the value to config/motion_vocab.json.
2. Implement and register it, updating its exhaustive type union and switch handling.
3. Add it to the motion demo.
4. Run npm run check-vocab, npm test and npm run typecheck in remotion/.

Python manifest validation reports field paths before Chromium is invoked. After rendering, ffprobe must confirm frame count, duration within one frame, size and fps. Windows and macOS both invoke node plus the CLI bin from the installed package metadata, without shell execution.

SceneAssets.tsx is an additional readiness barrier around each picture component. It preloads the scene's image/depth/layers/shadow, then supplies them through a shared image context before mounting ThreeCanvas. A late texture state update alone does not guarantee a new manual ThreeCanvas draw in a still render; this barrier is covered by the real large-texture pixel regression check as well as visual inspection.

## Part 8 text system

The 3D slot now mounts TextStack3D. The DOM slot is used only for the all-flat stack fallback. Pop3d captions are mounted once in Video above every scene with an independent fixed perspective camera; scene-camera movement never moves the captions. The existing background-scene slot uses a fixed camera for its 3D stack as well.

| File | Responsibility / props |
| --- | --- |
| text/fontCache.ts | Cached fetch/staticFile/OpenType parsing and CSS FontFace loading, each protected by delayRender. |
| text/geometry.ts | Kerning-aware OpenType M/L/Q/C/Z paths, Y flip, even-odd shapes, real ExtrudeGeometry, cap-height fitting and rounded-key geometry cache. |
| text/textLayout.ts | Role-height fitting, ordered stack overlap, clamped layout anchors, greedy caption lines and caption positions. |
| text/textMotion.ts | Exhaustive registered textEnter/textExit transforms for every configured value. |
| text/TextLighting.tsx | Ambient, key, fill and rim lights; unlit picture planes remain unaffected. |
| text/Text3D.tsx | Text, role, loaded font, face/side color, size/depth/bevel/shadow settings, world position, enter/exit and absolute frameInfo. |
| text/TextStack3D.tsx | Scheduled scene items, actual width fitting, Z depths, emphasis pulse and correct foreground ordering. |
| text/captionChunks.ts | Punctuation, maximum-word/character, gap, beat and scene phrase boundaries. |
| text/CaptionLayer3D.tsx | Stable final word positions, per-word pop/tilt/depth entry, active/emphasis colors and sizes. |
| text/CaptionFlat.tsx | The same word/phrase timing with CSS-loaded fonts and inexpensive HTML text. |
| text/CaptionLayer.tsx | Registered pop3d, flat and off implementations. |
| text/FlatTextStack.tsx | Flat stack fallback using the same schedule and entrance/exit transforms. |
| text/GlyphTest.tsx | Angled extruded font inspection including the requested counter glyphs. |

A text mesh uses front/side standard materials, darker extruded sides and three flattened black geometry copies for the soft-shadow recipe. Subtitle uses no extrusion or bevel. Emphasis uses accent color, 1.5x depth and a twelve-frame scale pulse after entrance. Text at layers 2/3 lies behind the foreground; renderOrder and foreground alpha maintain that occlusion even though text meshes join the transparent draw queue.

Stack order is always the scene-plan order. Baseline gaps are stack_overlap times the mean of neighboring line heights, so 0.55 deliberately overlaps the projected lines. Anchors are +0.42 for full-image/text-stack, +0.10 for text_only and -0.30 for split. The block is clamped/scaled into the frame, including the real camera's view of its forward text planes. Python schedules each item's absolute appearance and exit against the spoken words; see docs/SCENE_PLAN.md for the manifest fields.

Captions split at punctuation, maximum phrase words, gaps greater than twelve frames, and beat/scene boundaries. A phrase's window is first word start-2 through last word end+6. Unspoken words reserve their final positions but remain invisible. Each spoken word pops/tilts forward over six frames; the current word is accent/1.10x when highlighting is enabled, while emphasis remains accent/1.15x. Phrases wrap greedily, reducing the font when needed to stay within two lines. The pop3d font cap height starts at 0.17 world units. Flat captions preserve the timing and reserved-word layout using HTML.

### Owner controls

```sh
python run.py fonts list
python run.py fonts add path/to/font.ttf --name custom.ttf
python run.py fonts add path/to/font.ttf --name custom.ttf --force
python run.py fonts set heading custom.ttf
python run.py fonts set body custom.ttf --style calm
python run.py fonts set heading default
python run.py fonts test
python run.py fonts test --font custom.ttf
python run.py motion demo --captions pop3d
python run.py motion demo --captions flat
python run.py motion demo --captions off
```

Only TTF, OTF and WOFF1 files inside assets/fonts are accepted; WOFF2 is unsupported. The bundled heading/body defaults are Anton/Montserrat Bold with full OFL notices in assets/fonts/LICENSES.md. Set fonts.heading/body to a file name or empty for defaults. Change colors.primary/accent/shadow, text3d.sizes, depth, bevel, shadow_strength, side_darken, stack_overlap and enter/exit frames in style/visual.json or a profile. Captions use style pop3d/flat/off, font heading/body, a maximum word count and positions lower_third/center/upper_third/bottom; split maps lower_third to -0.70. No font name or channel-specific wording is hard-coded in scene components.

To add a text animation: add its value to motion_vocab.json, implement it in textMotion's exhaustive function and registry, include it in the demo, then run check-vocab, typecheck and npm test. The checker now covers text_enter, text_exit and caption_styles as well as the Part 7 values.

The font test uses a 25-degree view and shallow diagnostic extrusion so narrow Anton counters can be inspected. Actual video text uses the configured extrusion settings. Geometry tests verify open contours in O/A/B/8/P/Q/R/D/0/6/9/g/a/@. Missing glyphs warn rather than silently selecting another font; non-Latin text requires a suitable selected font. Part 9 only adds audio to the already captioned silent video.

Overlapping phrase windows give precedence to the newest phrase whose first word has started. The previous phrase stays until that instant; this prevents a six-frame tail from delaying the next chunk.
