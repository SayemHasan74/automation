# Images and video frames for a job

Owner pictures are stored under `data/jobs/JOB/inputs/owner_media/`. `map.json` and the database record their mode, ownership and scene assignment. Old versions of finished stage output remain available after edits.

Add your own pictures with `python run.py media add JOB FILE1 FILE2`. They default to owner-owned and `as_is`. Use `--mode restyle` to regenerate a picture, or `reference` to guide generation without the restyle difference check. `make SOURCE --media FILE --media-mode as_is` attaches pictures at creation; repeat `--media` for more files.

Use `media list JOB`, `media remove JOB FILE`, `media assign JOB FILE --scene 2`, or `media mode JOB FILE restyle`. Scene numbers start at one; scene IDs also work. Explicit assignments win. Otherwise a contact-sheet model matches pictures to scenes; if it is unavailable, pictures are spread evenly across the plan. Surplus pictures are kept in storage but produce a warning and do not displace explicit assignments.

A job accepts forty pictures by default, with a ten MB limit per image. Paths and extensions are checked. Pictures in `as_is` use no image-generation call or quota. A cover crop is used when it loses at most 35 percent of the picture. Otherwise the full picture is centered over a blurred, darkened copy. Depth and layer processing still run when enabled. This is Part 11's fitting rule; the owner's separate supplied-background layout remains deferred.

Run `python run.py media frames JOB VIDEO --count 8 --pick auto`. VIDEO may be a local file, a link or, if omitted, the job's source. `--every SECONDS` sets the approximate number of samples. `--scenes 1,2,3` assigns extracted pictures explicitly; `--pick none` postpones model matching.

The tool samples twice per second, rejects very dark, bright or blurry pictures, chooses clear pictures across the video's duration, then removes near-duplicates. It saves full-resolution pictures, timestamps and scores in `frames.json`, plus a labeled contact sheet. It reports when fewer distinct useful pictures exist than requested; it does not invent missing frames.

Frames from another person's video default to `own=false` and `restyle`. They cannot be changed to `as_is` without explicitly asserting `--own`; doing so writes an ownership warning to the job log. This flag is your statement that you have the right to use that footage. It does not grant permission. Uploaded owner pictures default to owned, but you remain responsible for their rights.

A map scene is an image, not a new renderer feature. Supply the actual map screenshots and assign them to scenes when geographic detail matters. The owner's requirement for four or five actual map stills, fully zoomed out through close-up, is saved separately; this part never claims a generated map preserves exact geography.

In Telegram, photos and image documents attach to the open draft. Captions `/restyle` and `/reference` choose other modes. A video caption `/frames 8` extracts frames instead of changing the source. `/media`, `/media remove N`, `/media mode N MODE`, and `/media scene N SCENE` manage the draft; `/draft` shows the count. `/go` carries all attachments and choices into the job. Upload and image limits also apply to albums.

After editing media on an existing job, resume from visuals. Normal cache checks use image contents, modes and assignments. To demand a new version even when content is unchanged, use redo.
