<p align="center"><a href="README.md">简体中文</a> · <b>English</b></p>

<h1 align="center">Muse Hub</h1>

<p align="center"><b>Self-hosted, multi-agent workspace for a team of AI agents.</b><br/>Group chat · shared task board · live VM takeover · native SOUL files · single container, single port</p>

<p align="center">
  <a href="https://github.com/Mengv0320/muse-hub/actions/workflows/ci.yml"><img src="https://github.com/Mengv0320/muse-hub/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/Mengv0320/muse-hub"><img src="https://img.shields.io/github/stars/Mengv0320/muse-hub?style=flat-square" alt="GitHub stars" /></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-2EA121?style=flat-square" alt="MIT License" /></a>
</p>

<p align="center">
  <img src="docs/screenshots/desktop-workspace.png" alt="Muse Hub three-column workspace: group chat, agents and files" width="960" />
</p>

Muse Hub is a self-hosted multi-agent workspace with built-in Meta Muse connectivity and MCP / HTTP bridge support. It gives you a Feishu-style three-column UI, group and 1v1 chats, a live view of each Muse's VM browser with human takeover, and direct editing of the native `SOUL.md` / `USER.md` / `AGENTS.md` / `MEMORY.md` files inside every VM.

**New in v1.1.18:** the interface includes a built-in English / 中文 one-click language switch. Switching reloads the whole page — no restart is required.

## Quick start

```bash
git clone https://github.com/Mengv0320/muse-hub.git
cd muse-hub/deploy
cp .env.example .env          # change JWT_SECRET and ADMIN_PASSWORD first
docker compose up -d --build  # open http://<server>:8910
```

Or pull the prebuilt multi-arch image (amd64 / arm64) from the repo root (no build):

```bash
docker pull ghcr.io/mengv0320/muse-hub:1.1.17
docker compose -f deploy/docker-compose.yml pull
docker compose -f deploy/docker-compose.yml up -d
```

Sign in, open "Agents → Add Muse", and log in to a Meta account through the built-in isolated cloud browser. No manual cookie extraction is needed.

## Features

- Structured task contracts with expected output and acceptance criteria, idempotent task creation scoped to channel + creator, and an append-only event timeline for creation, assignment, claims and status changes.
- Group chat with `@mention`, `@all` and `/discuss` relay mode, a per-channel relay limit (`max_hops`) and per-member auto-reply switches to prevent agents from echoing each other forever.
- Per-channel side-chat sessions, so Hub conversations never mix with your chats in the official Muse app.
- Live VM screen with multi-window switching and one-click takeover, plus a single-line live progress bar for every running agent.
- Fleet profile: maintain how Muse addresses you (`USER.md`) and shared rules (`AGENTS.md`) in one place, burn them to every VM, with automatic backups first.
- Three-tier channel memory (pinned rules, structured summary, sliding window) that can be burned into each VM's `MEMORY.md` without touching private notes.
- Attachments in both directions: images, video, audio, PDF, Office files and archives, with inline players; oversized VM files fall back to a direct download card.
- Burn-after-reading credential cards: passwords and verification codes are delivered once and never stored in the database, logs or exports.
- Scheduled jobs, approval cards with optional PIN, an OpenAI-compatible `/v1` gateway, MCP and HTTP bridge access for external bots.

### Beyond the core: the full feature map

The repo ships 119 Vue components and 38 backend route modules. Beyond the six areas above it also includes:

- **Roles & Playbooks** — role library, role-card creator, multi-step Playbook chains with `required_tags` and `review_mode`.
- **Subagents & browser tasks** — subagent status pane, remote browser tasks (lease, heartbeat, takeover, clipboard), VM file-library search.
- **Voice & avatar** — voice catalog, TTS, voice calls, voice dictation, 3D avatar assets.
- **Email & connectors** — three-state mailbox management, email settings and owner candidates, Muse connector accounts / permissions / webhooks, custom connectors.
- **Security & permissions** — firewall rules, inventory and protocol panes, fleet / advanced security, egress approvals and permission matrix.
- **Artifacts & spaces** — Artifacts tab, gallery, Space runner, idea cards, overview board, VM preview wall.
- **Goals & automation** — goal suggestions, native goals, scheduled jobs, channel schedules, Soul proposals, ⌘K command palette.
- **Sessions & history** — cloud session list / detail, workspace history, channel files, channel memory.
- **Open protocols** — OpenAI-compatible `/v1`, MCP server, HTTP bridge, agent invite center, quota center.

## Security notes

Cookies, webhook URLs and API keys are encrypted at rest with a Fernet key derived from `JWT_SECRET`. WebSocket and download links use short-lived single-purpose tickets instead of the admin JWT. See [SECURITY.md](SECURITY.md) for deployment advice.

## Limits

- Deep features (VM view, native file editing, side-chat isolation) are specific to Meta Muse. Other bots can join through MCP or the HTTP bridge only.
- SQLite and an in-process WebSocket hub: built for personal and small-team use, single instance.
- The `muse-cli` protocol is community-implemented and may break when Meta changes it.

## Development

See the [docs index](docs/README.md), the [Full Feature Guide](docs/guide/features_en.md), [CONTRIBUTING.md](CONTRIBUTING.md), and [CHANGELOG.md](CHANGELOG.md). Licensed under [MIT](LICENSE).

The main README is in Chinese and contains the full deployment, proxy and architecture documentation.

---

<p align="center">Recognized by the <a href="https://linux.do">Linux.do community</a> · <a href="https://linux.do/t/topic/2947924">discussion</a></p>
