# Find ideas without making automatic posts

`config/discovery.json` starts with empty `profiles` and `searches` lists. Put channel/profile/playlist URLs in profiles and plain YouTube search phrases in searches. The bot and CLI write machine-specific overrides to ignored `config/local_discovery.json`; those lists replace the corresponding committed lists.

```sh
python run.py sources list
python run.py sources add https://www.youtube.com/@YOUR_CHANNEL
python run.py sources remove 1
python run.py searches add "GTA Online route guide"
python run.py searches list
python run.py searches remove 1
python run.py discover --dry-run
python run.py discover --limit 5
```

Telegram equivalents are `/sources`, `/source add URL`, `/source remove N`, `/search add QUERY`, `/search remove N`, and `/discover`. Discovery alone never creates jobs in the CLI. Telegram shows candidates as saved ideas with Make buttons, leaving the choice to you.

Each source is listed flat with yt-dlp, using the same cookie-file-over-browser preference as downloads. A failing source is logged and skipped. Searches use YouTube's date-ordered search. Filters remove old or long videos, low-view candidates, missing GTA keywords, excluded terms and sources already present in ideas, jobs or seen sources. Unknown upload dates receive no recency bonus; missing views count as zero. Score combines log views, recency and a known like ratio. Optional Codex picking falls back to that order on failure.

The daily schedule runs inside the bot, not in a separate system scheduler. It checks Asia/Dhaka by default every thirty seconds, applies the weekday/catch-up settings, records one run per day and queues at most the configured number of jobs within the remaining daily video quota. These jobs stop at review. A missed run outside the catch-up window is not made up automatically.

```sh
python run.py schedule status
python run.py schedule time 19:00
python run.py schedule on
python run.py schedule off
python run.py schedule run-now
```

The running bot reloads configuration within a minute. Run-now also respects the once-per-day record. With empty sources, real discovery finds nothing; add sources before enabling the schedule. Set `discovery.enabled` false to prevent scheduled discovery without deleting your lists.
