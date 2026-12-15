# Publish only when you choose

All four platforms start in **export** mode. Approval writes local files until you deliberately enable an API mode. Nothing in discovery, the schedule, startup or updates approves a video for you. Keep `publish.allow_public` false until you understand the account's permissions.

| Platform | Modes | What happens after approval |
| --- | --- | --- |
| YouTube | export, api_private, api_public | Local files, private upload, or requested public upload |
| Facebook Page | export, api_draft, api_public | Local files, Page draft, or immediate Reel |
| Instagram | export, api_public | Local files or immediate Reel; no API draft |
| TikTok | export, api_draft | Local files or an inbox draft you finish in TikTok |

Choose modes in `config/local.json`, under `publish.modes`. Public modes also need `publish.allow_public: true`. Telegram asks you to type **YES** before any public target. The CLI `python run.py post JOB --platform instagram --mode api_public` asks the same question. Public posting cannot be undone by the bot.

Export writes `data/exports/JOB/PLATFORM/final.mp4`, `cover.jpg`, `post.json` and `post.txt`. Open the platform yourself, upload the video and cover, and copy its posting text. TikTok inbox uploads also need you to copy the supplied text in TikTok. A successful API upload is not repeated for the same job/platform unless you use `post ... --force`; this also applies if you already exported that platform and now want an API upload. Export itself always refreshes its local files when the publish stage runs. One failing platform does not undo a successful one.

## YouTube — OAuth desktop client

1. Sign in to [Google Cloud Console](https://console.cloud.google.com/) with the account that owns your YouTube channel. Create or choose a project.
2. Open **APIs & Services → Library**, find **YouTube Data API v3**, and enable it.
3. Open **Google Auth Platform** (or **OAuth consent screen**), configure the app, and add your Google account as a test user while the app is in testing.
4. Open **Clients → Create client**, choose **Desktop app**, and download the client JSON. Keep it outside committed files, for example in `data/secrets/`.
5. In `.env`, set `YOUTUBE_CLIENT_SECRETS_FILE` to that JSON's path. Run `python run.py auth youtube` and choose your channel in the browser. Only the YouTube upload scope is requested.
6. Run `python run.py auth status`. Set the YouTube mode to `api_private` first. Approve one reviewed video and inspect it in YouTube Studio.
7. Only when ready, enable public mode and its extra confirmation. Google may force uploads from an unaudited project to **private**; the result reports the actual returned privacy. Change it yourself in Studio if permitted. Cover upload failure is a warning; it does not discard the uploaded video.

Tokens are stored in ignored `data/secrets/youtube_token.json`, refreshed when possible, and restricted to owner-only access on macOS. Google testing-mode refresh tokens may expire and require `auth youtube` again. The installed-app browser flow is an OWNER step and was not executed during implementation. See the [official upload reference](https://developers.google.com/youtube/v3/docs/videos/insert).

## Facebook — Page Reels

1. Use a **Facebook Page** you manage. A personal-profile token is not a Page publishing credential.
2. Open [Meta for Developers](https://developers.facebook.com/), create an app for your business use, and add the appropriate Facebook/Page API use case.
3. In the app dashboard and Graph API Explorer, obtain the required Page permissions, including `pages_manage_posts`; complete App Review or business verification when Meta requires them.
4. Select your Page and obtain its **Page access token** and Page ID. Put only these values in `.env` as `FACEBOOK_PAGE_TOKEN` and `FACEBOOK_PAGE_ID`.
5. Start with `api_draft`, approve one job, and inspect the Page's drafts. Switch to `api_public` only when wanted and after enabling the public switch.

The provider initializes `/video_reels`, uploads bytes with `Authorization: OAuth`, offset and file-size headers, checks processing and finishes the session. Meta's current guide has a table inconsistency saying `complete`; its working example and enum use `finish`, which this implementation follows. The API description uses the caption plus hashtags as specified; all other text remains in the export package. **Untested with real credentials.** Reference: [Meta Reels Publishing API](https://developers.facebook.com/docs/video-api/guides/reels-publishing).

## Instagram — professional account, immediate publishing

1. Use an Instagram **Business or Creator** account.
2. In [Meta for Developers](https://developers.facebook.com/), create the appropriate Instagram app/use case and configure **Instagram Login** for your professional account.
3. Authorize the content-publishing permissions, complete any required App Review, and obtain the professional account ID and a long-lived Instagram user token.
4. Put `INSTAGRAM_USER_ID` and `INSTAGRAM_ACCESS_TOKEN` in `.env`. Run `python run.py auth status`; it warns when a reported expiry is within ten days. `python run.py auth instagram-refresh` refreshes an eligible long-lived token.
5. Prefer export until the account's upload capability has been verified. `api_public` publishes immediately and has no draft mode. Telegram and the CLI require the extra typed YES.

**Current documentation limitation:** Meta's current content-publishing guide says resumable `upload_type=resumable` is limited to Facebook Login for Business, even though Part 10 requests Instagram Login. The provider requests the specified resumable session, uses the returned URI when offered, and refuses clearly if none is returned. It does not invent a hosted-video URL, switch login systems or silently claim success. Keep export enabled if your login cannot obtain a resumable URI. The provider is **untested with real credentials**. See [Meta content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing).

## TikTok — inbox draft only

1. Create a developer app at [TikTok for Developers](https://developers.tiktok.com/).
2. Enable the Content Posting API's **Upload** capability and obtain approval for `video.upload`.
3. Register the redirect `http://localhost:8902/` for the appropriate app platform. Put `TIKTOK_CLIENT_KEY` and `TIKTOK_CLIENT_SECRET` in `.env`.
4. Run `python run.py auth tiktok`. Approve access in your browser. The local callback validates state and uses a PKCE verifier; tokens are stored in ignored `data/secrets/tiktok_token.json` and refreshed automatically when possible.
5. Choose `api_draft`, approve a reviewed video, then open TikTok's inbox notification. Finish editing, paste the supplied text and publish yourself.

Direct posting is deliberately absent. Unaudited clients have restrictions, and the requested integration is inbox upload only. File upload uses sequential chunks and Content-Range; its final chunk includes any remainder according to the current transfer guide. **Untested with real credentials.** See [TikTok upload](https://developers.tiktok.com/doc/content-posting-api-get-started-upload-content) and [media transfer](https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide).

## Limits and troubleshooting

Default caps are three videos, forty Codex calls, forty image calls and **five API upload attempts per local day**. Export does not consume upload quota. Failures after an API attempt begins still consume an attempt. Keep these limits low: platforms can restrict accounts that upload many near-identical videos. Each platform also applies its own changing account/project quotas.

Never paste tokens into Telegram, scripts or committed config. Keep them in `.env`, with OAuth files in ignored `data/secrets/`. `auth status` reports status, not values. A token can be set and still lack the necessary account permission; the first real owner test is essential. If a network interruption leaves upload status uncertain, inspect the platform before forcing another attempt.

`publish.meta_api_version` defaults to the currently documented `v27.0`; it is configurable when Meta versions change. Export remains usable without any publisher credentials.

## Dashboard connections

Settings → Platforms → Connect starts the existing YouTube or TikTok browser sign-in flow on the PC. Its status updates while the owner signs in. Disconnect moves the saved token to trash. Facebook and Instagram use their existing credential fields and setup instructions. Enabling public publishing still requires typing YES, and each video still requires approval.
