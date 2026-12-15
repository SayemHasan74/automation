# Daily sources and covered topics

Discovery profiles are objects with `url` and `style`; searches use `query` and `style`. Older string entries are accepted as style `auto`. Machine-specific changes are written to ignored `config/local_discovery.json`.

Use `python run.py sources add URL car-guide`, `sources style 1 update-news`, or `searches add "GTA car location" car-guide`. Lists show the style. Telegram equivalents are `/source add URL [STYLE]`, `/source style N NAME`, `/search add QUERY [STYLE]`, and `/search style N NAME`. Without a trailing style, a search keeps its whole query.

`python run.py mychannel add URL` registers one of your own channels. Use `mychannel list`, `remove N`, or `sync`. Telegram has the same `/mychannel` actions. Sync reads up to 300 titles per channel using flat extraction; it does not download every video. It also runs with the daily backup.

Created job titles and posted titles are remembered in `known_topics`. A source summary is recorded at creation; the actual script title is added when available. Discovery first compares title words against all known titles with a Jaccard overlap threshold of 0.6. It then compares remaining candidates in groups of forty against the 200 most recent known titles using the topic_dedupe task. Untrusted titles are delimited as data.

The model cannot discard more than seventy percent of that remaining list. If it tries, the highest-scored proposed duplicates are kept and a warning explains why. Failure of that model pass warns and keeps candidates. `python run.py discover --dry-run --show-dropped` shows excluded titles and reasons.

Manual creation only warns about a similar available title or summary; it never blocks on topic similarity. Exact source-URL duplicate protection is unchanged and still supports `--force`. Source styles follow each candidate into the daily job's saved choice, and the daily message explains the style and reason. Every daily video still waits for human review; none is automatically published.
