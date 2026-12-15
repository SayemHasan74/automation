# The dashboard

Start `python run.py serve` and open the address it prints. The dashboard is at `/`; `/live` remains the small diagnostic log page. Add `--dry-run` to use fake content providers and real local rendering tools. The owner still approves each video, and Export only saves posting files on the PC.

## Screens and files

The application uses plain HTML, CSS and browser JavaScript modules in `web/`. There is no UI framework, npm dependency, build step, external font or CDN. `index.html` hosts the header, content, status, modal and toast areas. `css/tokens.css` keeps the approved demo variables; `css/app.css` supplies the responsive layout.

`js/main.js` starts the app and shell. `api.js` owns JSON requests, uploads and authentication errors. `store.js` owns the shared state, `router.js` owns hash navigation, and `sse.js` reconnects durable streams. `components/` contains reusable controls. `views/` contains screens, and `views/job/` contains the seven job tabs.

To add a future screen, create `web/js/views/your_screen.js` exporting `view(route)`, which returns `{node, close?}`. Add one entry to `web/js/views/index.js`, such as `your_screen: () => import('./your_screen.js')`. Ideas, Styles, Assets, Schedule, Health and Settings load their real management screens on demand. Styles also supports the profile editor sub-route.

## Safe rendering and accessibility

Use `h(tag, props, ...children)` from `dom.js`. It creates actual elements and inserts strings as text nodes; API values, owner text, filenames and terminal lines never become markup. Do not use `innerHTML`. The Node test feeds an executable-looking image string through this builder and checks that it stays text.

Forms have explicit labels. Native modal dialogs trap focus, support Escape and restore their opener. Tabs support arrow keys, Home and End. Controls have visible keyboard focus; mobile targets are at least 40 pixels and generally 44 pixels. Reduced-motion preferences disable animation. The eight requested navigation links scroll inside the mobile bottom bar without widening the page.

The approved dark background and lime accent remain unchanged. UI UX Pro Max was installed and read; its modal-focus guidance and accessibility checklist were applied. The owner’s explicit system fonts, plain JavaScript stack and approved demo take priority over the skill’s generic design recommendations.

## Live updates

One global EventSource reads all durable job events. The Job page additionally reads its human and terminal streams. Reconnects preserve the last event ID using the server’s `after` cursor, deduplicate replayed IDs, back off exponentially, and poll history every two seconds after three failures. State is refreshed every five seconds. Failed connections show the retry banner.

Progress, cards, table rows and log lines update through keyed DOM nodes. A live event does not rebuild the page or replace an editing form. Human progress lines replace the previous line with the same key. Terminal updates are batched with requestAnimationFrame, and at most 3,000 lines enter the DOM; older chunks use durable byte offsets. Finished jobs close their streams after reading the remaining history.

Tabs load their own data. A changed stage refreshes a clean tab; an unsaved editor is retained. Navigation and closing the page warn about unsaved edits. Job mutations immediately refresh status and disable stale approval controls while that refresh finishes.

## Drafts and editing

New video reads and autosaves the same server draft used by Telegram. Uploaded files use opaque upload IDs, and media ownership, overrides and frame extraction choices persist on the server. A failed request retains the form. Instructions-only jobs analyze the owner’s brief, then use the normal fact-check and script stages; they do not claim to have inspected nonexistent footage.

Saving script or scene-prompt edits creates a version but waits for an explicit rerun. Changes to the script can also affect scene planning, so the rerun starts at scene_plan and then reaches voice. Stale edits cannot be approved as a finished new video. Caption edits use the existing owner-edit overlay, and packaging redo asks before replacing it.

Export stays selectable without credentials. Account modes without local credentials are disabled. Public posting additionally requires YES and the server’s public-publishing switch; dry-run servers refuse every account-posting mode. No approval modal submits by itself.

## Tests

Run:

```sh
python run.py ui test
python -m pytest
```

UI unit tests use Node’s built-in runner with no npm packages. Browser tests are marked `browser` and automatically skip when Python Playwright, Chromium, Node, Remotion or FFmpeg is missing. To enable them:

```sh
python -m pip install playwright
python -m playwright install chromium
python -m pytest tests/test_part13a_browser.py -q
```

Those tests start `python run.py serve --dry-run` on a free loopback port with temporary storage. They use a synthetic owner image and an explicitly mocked offline voice list. They render actual playable MP4 files, test both screen sizes, approve only exports, check the public YES guard without posting, and record folder-opening requests instead of launching Finder or Explorer. Screenshots are written to `docs/ui_screens/`.

`python tests/ui/readonly_review.py` selects a saved finished real video when one exists. It copies that job and a database backup into ignored test storage, starts a read-only server with no worker or scheduler, and checks every job tab. Original job file sizes and modification times are checked before and after; no real generation or publication is started.

## Management controls

`components/schemaform.js` builds typed controls from the config schema; `labels.json` supplies editable plain labels and help. Add a dotted setting path to that JSON to override its automatically readable label. `editor.js` tracks saved values, Save/Discard and navigation warnings; `history.js` compares and restores saved files. All management writes use AppService; the `manage` CLI command exposes the same actions with a JSON body file.
