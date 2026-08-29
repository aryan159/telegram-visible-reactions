# Visible Reactions for Telegram

Identifiable, one-tap reactions for Telegram channel posts.

Instead of Telegram's anonymous channel reactions, this bot attaches inline reaction buttons and records the Telegram user who clicked each one. By default, reactor names are visible directly on the buttons, with a **Who reacted** button for a compact list.

The bot is designed to be self-hosted today and multi-tenant/hosted later: one bot process can serve many channels, with per-channel configuration stored in the database.

## What it looks like

```text
❤️ Alice, Bob +2
😂 Maya
🔥 0
🥹 Sam

[ 👥 Who reacted ] [ 💬 Comments ]
```

A user can have one reaction per post. Tapping the same emoji removes it; tapping another emoji switches it.

## Important Telegram behavior

Adding an inline keyboard to a channel post hides Telegram's native **Comments** button. This project preserves comments by watching the post's automatic forward in the linked discussion group and adding a replacement **💬 Comments** button that opens the correct thread.

For safety, if a channel has a linked discussion group but the bot cannot observe the corresponding forwarded message, the bot leaves the channel post untouched rather than attaching reactions and accidentally removing access to comments.

Relevant Telegram docs:

- Bot API: https://core.telegram.org/bots/api
- Discussion groups: https://core.telegram.org/api/discussion
- Telegram message/thread deep links: https://core.telegram.org/api/links
- Bot API 6.4 change allowing bots with `can_edit_messages` to edit reply markup on messages written by other channel administrators without the 48-hour limit: https://core.telegram.org/bots/api-changelog#december-30-2022

## Features

- Post normally from Telegram; no special publishing workflow.
- Automatically attaches reactions to new channel posts.
- Stores stable Telegram user IDs plus current display names/usernames.
- Publicly attributable reaction labels (`names` mode) or compact counters (`counts` mode).
- Preserves linked discussion comments with a custom Comments button.
- Media-group/album coalescing: one reaction block per album.
- SQLite for easy local development; PostgreSQL for deployment.
- Docker + Docker Compose.
- Multi-channel data model from day one.
- Admin-only configuration commands.
- Existing inline keyboards are left untouched instead of being overwritten.

## Setup

### 1. Create a bot

Create a bot with `@BotFather` and copy its token.

### 2. Add it to your channel

Add the bot as a channel administrator and grant **Edit Messages** permission. It does not need permission to publish posts for the normal workflow.

If your channel has a linked discussion group, add the bot as an **administrator in that group as well**. This is necessary so it reliably receives the automatic forwarded copy used to reconstruct the Comments link.

### 3. Configure

```bash
cp .env.example .env
```

Set `BOT_TOKEN` in `.env`.

For a quick local setup, keep the default SQLite URL. For Docker Compose, the bot uses the included PostgreSQL service automatically.

### 4. Run with Docker Compose

```bash
docker compose up -d --build
```

The container runs the database migration before starting the bot.

### 5. Check setup in Telegram

Open a private chat with your bot:

```text
/status @your_channel
```

You should see checks for channel edit permission and linked-discussion access.

Then publish a normal channel post. Reactions appear after a short delay.

## Commands

```text
/status @channel
/setreactions @channel ❤️ 😂 🔥 🥹
/setmode @channel names
/setmode @channel counts
```

Only a Telegram administrator of the target channel can change its settings.

`/setreactions` applies to new posts. Each post snapshots its reaction choices when it is first instrumented so later configuration changes cannot reinterpret old button callbacks.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `BOT_TOKEN` | required | Telegram Bot API token |
| `DATABASE_URL` | SQLite | SQLAlchemy async database URL |
| `DEFAULT_REACTIONS` | `❤️,😂,🔥,🥹` | Default reactions for new channels |
| `DISPLAY_MODE` | `names` | `names` or `counts` |
| `MAX_VISIBLE_NAMES` | `3` | Names shown directly on each reaction button |
| `ALBUM_DEBOUNCE_SECONDS` | `1.0` | Wait for all items in an album |
| `DISCUSSION_WAIT_SECONDS` | `3.0` | Wait for linked-discussion forwarding before attaching markup |
| `LOG_LEVEL` | `INFO` | Python log level |

## Current limitations

This is an MVP, intentionally kept small.

- It uses long polling, not webhooks yet.
- Per-post concurrency locking is process-local. One process is safe; a horizontally scaled deployment should use a distributed/advisory lock or coalesced refresh queue.
- `Who reacted` uses Telegram's callback alert, so very large reactor lists are truncated. The buttons themselves show the first few public names. A hosted version should add a Mini App/web view for large lists.
- Native Telegram channel reactions are separate and remain anonymous. For the cleanest UX, disable native reactions on channels using this bot.
- Posts that already contain an explicit inline keyboard are skipped.
- Posts missed during a sufficiently long outage are not automatically backfilled.
- Existing historical posts are not backfilled.
- Albums use one selected message in the media group as the keyboard anchor; this should be tested across Telegram clients before claiming perfect presentation everywhere.
- The replacement Comments deep link should be tested on public and private discussion groups across iOS, Android, Desktop and Web before a commercial launch.

## Data and privacy

The service stores:

- Channel ID and configuration.
- Channel post message IDs.
- Linked discussion message IDs where relevant.
- Reactor Telegram user ID.
- Reactor first/last name and username as most recently observed.
- Selected reaction and timestamp.

Telegram user IDs are the stable identity key; display names and usernames can change.

If you offer this as a hosted service, disclose clearly that these are **identifiable reactions**, because users may otherwise assume channel reactions have Telegram's normal anonymity semantics. Add a privacy policy, deletion/retention controls, and appropriate data-subject handling before charging customers.

## Hosted-service path

The current design already supports many customer channels in one database and one bot process. A practical hosted roadmap is:

1. Harden this MVP on one real channel.
2. Move production to PostgreSQL on the VPS.
3. Add webhook delivery, health checks, metrics and alerting.
4. Add a small web onboarding/dashboard for channel owners.
5. Add tenant ownership records and explicit authorization/audit logs.
6. Add billing and plan limits.
7. Add a full reactor-list web/Mini App UI and analytics.
8. Add distributed refresh/rate-limit handling if multiple worker processes are needed.
9. Add backups, retention/deletion tooling, privacy policy and terms.
10. Evaluate Telegram 10.3 rich-message buttons once client support matures; they may eventually reduce the need for replacement comment UI.
11. Optionally add white-label or customer-specific managed bots later.

A single shared bot is simpler operationally than a bot/container per customer and is the recommended starting point.

## Development

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
alembic upgrade head
pytest
visible-reactions
```

Lint:

```bash
ruff check .
```

## License

AGPL-3.0-only.

You can run a paid hosted service using AGPL software. The choice here is intentional for an open-source SaaS project: network-accessible modified versions remain subject to AGPL source-sharing obligations. As the copyright owner, you can revisit or dual-license future versions if the business model calls for it.
