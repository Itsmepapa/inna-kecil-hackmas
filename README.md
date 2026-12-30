# Inna Kecil 🌙 — personal agent for a horror creator

Built for **Fly.io Hack-mas 2026** (26 Dec 2026 – 1 Jan 2027).

A personal agent in Bahasa Indonesia for Big, a daily horror-video creator
(Facebook Page *Reels Horor*, TikTok `@reels.horor`, YouTube `@reels.horor3d`)
who also hunts free-only opportunities (free mints / whitelists). It lives on
a **Fly.io Sprite** and searches the web through a **Sprites connector
(Tavily)** — the API key is held by Fly and never enters the Sprite.

## What it does

- Daily summary in WITA: next *Horor Malam* episode (22.00 WITA), watchlist
  countdowns (free mints, whitelist windows), and the owner's hard rules
  (free only, no deposits, public mints need approval with rupiah figures).
- Indonesian commands: `ringkasan hari ini`, `jadwal horor malam`,
  `pantau mint gratis`, `tambah pantau <nama>`, `aturan`.
- `pantau mint gratis` queries Tavily through the Sprites connector gateway
  (`http://sprite.internal/v1/gateway/tavily/<connection_id>/search`) and
  falls back to the local watchlist when the gateway is not configured.
- Zero dependencies: Python stdlib only, persistent JSON state on the Sprite.

## Run locally

```bash
python3 agent.py            # http://localhost:8080
python3 -m pytest tests -q  # or run the test functions directly
```

## Deploy to a Sprite

1. Create a Fly.io account (Free plan: $1 credit, no card, covers Sprites).
2. Install flyctl and sign in: `fly auth login`
3. Create the Sprite with a web service:
   `fly sprites create inna-kecil --skip-console --service web:8080`
4. In the Fly dashboard: organization → **Connectors** → **Add connection**
   → **Tavily** (OAuth) → grant access to the `inna-kecil` Sprite.
5. Copy this repo onto the Sprite, then inside it:
   `bash scripts/setup-sprite.sh`
   It runs the tests, discovers the Tavily connector, sets
   `TAVILY_GATEWAY_URL`, and registers the agent as a Sprite service.
6. Open the Sprite URL — the dashboard and `/health` prove it is live;
   `/health` reports `"connector_tavily": true` once the connector is wired.

## Why a connector

The agent needs live search, but the owner is strictly free-only and keys
must not leak into prompts or files. Sprites connectors keep the Tavily
credential encrypted in the Fly organization; the Sprite only ever calls
the gateway. That is exactly the Hack-mas requirement: an agent on a
Sprite using at least one connector.
