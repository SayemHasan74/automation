# Live activity and local server

Run `python run.py serve` from the installed project. Open http://127.0.0.1:8765/live on that computer. `serve --dry-run` uses fake providers; `serve --open` also opens the page. `serve --host HOST --port PORT` changes the listening address for this run. The terminal must stay open while the app runs.

Part 12 provides an engine, an API and a small diagnostic page. The full dashboard screens are Part 13. The diagnostic page already shows the human activity timeline above the raw terminal output, a job picker, progress and the thirteen stages. Each panel has its own scroll-pause switch. The terminal also has a filter and Copy all.

The human log explains work in plain English. The terminal log shows application records and actual tool output, including FFmpeg, Codex and Remotion. Both are saved for replay. A long operation sends occasional “Still working…” messages; an unknown ETA is displayed honestly until there is useful timing history. Waiting for owner approval can leave progress below 100 percent because publishing is still pending.

`python run.py bot` starts the same service with Telegram, the runner, scheduler and server. Set `dashboard.enabled` false to omit the server in bot mode. Only one app process can own a data directory. When the app is already open, use `python run.py make LINK --queue`; it saves a job without competing with the worker. If the app is closed, that command tells you to start it.

To use a phone on the same trusted Wi-Fi, set dashboard.host to the computer's specific LAN address in config/local.json, then start serve. Open that address with port 8765 and /live on the phone. Binding to another address requires DASHBOARD_TOKEN. The first start generates one in .env, keeping its other lines. It is printed once only in an interactive terminal; redirected logs receive a notice rather than the secret. Tap Enter token on /live. The browser keeps it in that tab's session storage and sends it in an Authorization header, never in a URL. Telegram /dashboard sends the address and token requirement, not the token.

On Windows, allow the Python app through the firewall for your private network if Windows asks. Do not allow a public-network exception just to make the page reachable. The server's Host check accepts loopback names and the configured host; use the actual configured LAN address rather than a different alias. Cross-origin requests are rejected.

For access away from home, use Tailscale on your devices and configure the server for the computer's Tailscale address with a token. That keeps access on your private device network. Never expose this server directly to the public internet with router port forwarding. Setting a token does not turn this local tool into an internet hosting service.

Folder opening happens on the computer running GuideForge. Local requests can open allowlisted project folders in Finder or Explorer. Requests from another device receive the path and a download/list link instead. Files support video seeking; private settings, secrets, the database, traversal paths and linked escapes cannot be downloaded.

Approval rules remain unchanged. Public API posting needs both publish.allow_public and the exact confirmation YES. Dry-run mode only exports. Saved posting-text edits are kept over generated packages, and a packaging redo returns a conflict until replacement is explicitly confirmed.

The acceptance evidence and screenshots are listed in PART12_ACCEPTANCE.md. Windows execution and a live Telegram connection were not available for local acceptance; the offline tests cover their boundaries.

## Management and installation

Open `/` for the complete dashboard. Settings → Dashboard access changes the listening address after restart and lets the PC owner reveal or rotate the network token. Secret editing, account sign-in and token actions are restricted to the PC's loopback connection. Notifications default off; enable them in Settings and grant browser permission.

In Chrome or Edge, use the address-bar Install action or browser menu → Install GuideForge. On a phone use the browser's Add to Home Screen action. Installation, service workers and notifications require a secure browser context: localhost qualifies on the PC; a phone's plain LAN HTTP address may offer only a bookmark. The service worker never caches responses.
