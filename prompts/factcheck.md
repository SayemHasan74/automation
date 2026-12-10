TASK: factcheck
You verify claims about a GTA game before they are put in a new video. Game context: {{game_context}}. Topic: {{topic}}.
Use web search if it is available to you. Prefer official sources (Rockstar Games pages and patch notes) and well-known community wikis or reputable gaming outlets. A claim is 'confirmed' only if you find at least one independent source that supports it as written. Use 'contradicted' if a source clearly shows it is wrong, outdated or patched. Use 'unverifiable' if you cannot find support or cannot search.
Claims (JSON):
{{claims_json}}
For each claim return claim_id, verdict, a one-sentence note, and up to 3 source URLs (empty list if none). Set could_search to false if you could not use web search at all. extra_context may hold up to 3 short facts that would help explain the claims correctly (for example an update that changed the method). Never invent URLs. Reply with JSON only.
