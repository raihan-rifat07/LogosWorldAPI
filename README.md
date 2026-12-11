<!-- ==================== HEADER ==================== -->

<p align="center">
  <img src="https://raw.githubusercontent.com/raihan-rifat07/LogosWorldAPI/main/frontend/public/logo.svg" alt="LogosWorldAPI Logo" width="110">
</p>

<h1 align="center">LogosWorldAPI</h1>

<p align="center">
  <strong>Unofficial Reference API + Web UI for logos-world.net</strong>
</p>

<p align="center">
  Famous brand logos (PNG &amp; SVG), search, browse by category, download.
  <br>
  Built with FastAPI, Python, SQLite, and Vue 3 + Vite.
</p>

<p align="center">
  <a href="https://github.com/raihan-rifat07/LogosWorldAPI">
    <img src="https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github" alt="GitHub">
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/github/stars/raihan-rifat07/LogosWorldAPI?style=for-the-badge&logo=github&label=Stars" alt="Stars">
  <img src="https://img.shields.io/github/forks/raihan-rifat07/LogosWorldAPI?style=for-the-badge&logo=github&label=Forks" alt="Forks">
  <img src="https://img.shields.io/github/issues/raihan-rifat07/LogosWorldAPI?style=for-the-badge&label=Issues" alt="Issues">
  <img src="https://img.shields.io/github/last-commit/raihan-rifat07/LogosWorldAPI?style=for-the-badge&label=Last Commit" alt="Last Commit">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Vue-3.5-4FC08D?style=flat-square&logo=vuedotjs&logoColor=white" alt="Vue">
  <img src="https://img.shields.io/badge/Vite-8-646CFF?style=flat-square&logo=vite&logoColor=white" alt="Vite">
  <img src="https://img.shields.io/badge/SQLite-Cache-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite">
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#features">Features</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#api-reference">API Reference</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#deployment">Deployment</a>
</p>

---

## Screenshots

The verification screenshots from the 2026-12-04 run were pruned from the
repo in the 2026-12-05 cleanup (old vanilla-UI shots and pre-English shots).
The four latest English-UI shots (home desktop/mobile, gallery desktop,
admin desktop) are kept in the local workspace only, not in this repo.

Run the app locally (see Installation) and open `http://127.0.0.1:8000` to
see the UI. No live demo exists yet — see Deployment.

## Overview

**LogosWorldAPI** is an unofficial reference API + web UI for
[logos-world.net](https://logos-world.net) — famous brand logos (PNG &amp;
SVG), search, browse by category, download.

Upstream has **no official/public API** — this service scrapes its public
HTML (politely: ≤1 req/s, 15 s timeout, 2 retries, cached). It respects
robots.txt (never fetches `/wp-admin/`, `/?p=`, `/?az=`; the letter filter is
applied locally, never via `?az=`). Do not bulk-mirror the catalogue.

### Project Highlights

| Component | Technology |
|---|---|
| Backend | Python + FastAPI |
| Frontend | Vue 3.5 + Vite + Element Plus |
| Cache | SQLite (`data/cache.sqlite3`) |
| Authentication | Single admin, PBKDF2 hash + HMAC-signed HttpOnly cookie |
| Catalog Source | Public logos-world.net HTML (scraped) |
| Deployment | Render (`render.yaml` included, not deployed yet) |

## Trademark note (read first)

All logos are trademarks of their respective owners. Logos-World.net is neither
endorsed by nor affiliated with any rights holder and **cannot grant any rights**
to use protected materials. This API serves logos for **informational/reference
purposes only**; use is at your own risk, and commercial use needs the rights
holder's permission. The same notice is shown in the UI on every brand page and
sent as an `X-Trademark-Notice` header on downloads. Source brand pages are
always linked. If you are a rights holder, takedowns go through
logos-world.net's DMCA page.

## Features

### Catalog & Discovery

- 41 categories discovered from the home-page footer (all verified).
- Home TOP LOGOS / NEW LOGOS (12 each, cached 1 h).
- Category browsing with pagination and local letter filter.
- Brand pages with PNG/SVG file lists (Apple = 48 PNG + 12 SVG).
- Substring search over the locally indexed catalogue (upstream has no search API).
- Direct PNG/SVG downloads proxied from upstream, with `Content-Disposition: attachment`.

### Web UI

- Full MoeGallery frontend (Vue 3.5 + Vite + Element Plus), adapted to the real logo catalogue.
- Hero slideshow (TOP LOGOS, 5.6 s auto-advance, filmstrip rail).
- Gallery (category/letter/sort toolbar + justified masonry + infinite scroll).
- Brand detail modal with a PNG/SVG download picker (real file list + sizes).
- Categories, brand index, ratings/tags, and search views.
- All user-facing text is English; floating pill header; own hand-written logo (no copied logo/image).

### Admin Panel

- Real single admin: Dashboard (stats), Brands (list + hide/unhide + refresh), Settings (featured order, cache clear, password change).
- Hidden brands are excluded from search, gallery, top/new.
- Featured slugs override `/api/top` (and the home slideshow) when set.
- Upload / import / share / update-center pages are **not** applicable to this project (logos come from upstream, nothing is uploaded here) — their nav entries were removed, not faked.

## Architecture

```mermaid
flowchart TD
    U[Browser] --> F[Vue SPA - frontend/dist]
    F --> API[FastAPI Application]

    API --> CAT[Catalog Service]
    API --> ADMIN[Admin Service]
    API --> CACHE[(SQLite Cache)]

    CAT --> SCR[Scraper - polite, 1 req/s]
    SCR --> UP[logos-world.net HTML]
    CAT --> CACHE
    ADMIN --> CACHE
```

### Request Lifecycle

1. The frontend requests catalog information from the FastAPI backend.
2. The backend serves cached data from SQLite when fresh.
3. On a cache miss it scrapes the public upstream HTML page (≤1 req/s, 15 s timeout, 2 retries).
4. Downloads proxy the direct upstream file and cache the bytes for 7 days.
5. Admin actions (hide, feature, refresh, cache clear) operate on the same SQLite cache.

## API Reference

**Base URL (local)**

```text
http://127.0.0.1:8000
```

API version: **v1.0.0**

### Catalog

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | No upstream call. `{status, version, upstream, cache, indexed_brands, uptime_s}` |
| `GET` | `/api/categories` | 41 categories discovered from the home-page footer (all verified) |
| `GET` | `/api/top` / `GET /api/new` | Home TOP LOGOS / NEW LOGOS (12 each, cached 1 h) |
| `GET` | `/api/category/{slug}?page=1&letter=` | Upstream category page, cached 24 h. `letter` filters the fetched page only (upstream `?az=` is robots-disallowed) |
| `GET` | `/api/search?q=&category=&page=1&per_page=24` | Substring search over the **locally indexed catalogue only** — upstream has no search API. Response says so in `note` |
| `GET` | `/api/brand/{slug}` | Brand page + PNG/SVG file lists. Apple = 48 PNG + 12 SVG |
| `GET` | `/api/download/{slug}/{kind}/{file}` | Proxies the direct upstream file, `Content-Disposition: attachment`, `X-Trademark-Notice` header, bytes cached 7 d. 404 for unknown files — never serves a guessed path |

Errors: upstream 404 → our 404; upstream 403/timeout/5xx → 502
`upstream_unavailable`. Rate limit: 60 req/min/IP on `/api/*` (429 +
`Retry-After`).

### Gallery Shim (MoeGallery-compatible, for the Vue UI)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/images`, `/api/images/{id}`, `/api/works`, `/api/works/{id}`, `/api/characters`, `/api/characters/{id}` | MoeGallery-compatible shim (see `logosworld/gallery_shim.py`). Works = categories, Characters = brands, Images = brands as image-like objects. `GET /api/search` also returns `images`/`works`/`characters`/`tags` for the Search view |
| `GET` | `/media/{id}/{variant}/{version}` | Caching proxy for the brand's upstream emblem/preview image (used by the Vue image components) |
| `GET` | `/api/settings/public`, `/api/install/status`, `/api/auth/*` | MoeGallery-compat: public settings (hero slideshow = TOP LOGOS), install always `installed: true`, auth is the admin session below |

### Admin (all `/api/admin/*`, cookie auth, 401 without it)

Open `/login` (username `admin`, password from `ADMIN_PASSWORD`). No default
password exists anywhere in the code — **without `ADMIN_PASSWORD` set, admin
login returns 503 `admin_disabled`**.

Auth: password hashed with PBKDF2-HMAC-SHA256 (stdlib) and stored in SQLite;
changing it from Settings updates the stored hash. Login issues an HMAC-signed
HttpOnly cookie (12 h). Login is rate-limited to 5 attempts/min/IP (429).
Passwords are never logged.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/admin/stats` | Cached brands, indexed brands, file-cache count/size, last upstream ok/fail + time, uptime |
| `POST` | `/api/admin/cache/clear` `{scope: brands\|files\|all}` | Clears cached brands/pages/index and/or downloaded file bytes |
| `GET/POST` | `/api/admin/hidden` | Hidden brand slugs — hidden brands are excluded from search, gallery, top/new (public endpoints filter them) |
| `GET/POST` | `/api/admin/featured` | Featured slugs in order — when non-empty, `/api/top` (and the home slideshow) returns them in that order instead of upstream TOP LOGOS |
| `POST` | `/api/admin/brand/{slug}/refresh` | Force re-scrape one brand |
| `POST` | `/api/admin/password/change` `{current, new}` | New password min 8 chars |

## How the upstream data works (verified live 2026-12-04)

- Brand page `/{slug}-logo/` carries two POST forms: `/allpng/` (dfold + post_id)
  and `/allsvg/` (dfold with a per-brand suffix, e.g. `Apple_281123` — always
  scraped, never guessed).
- Each returns an HTML file list (48 PNG / 12 SVG for Apple). Direct files:
  `/imageup/{dfold}/{file}` (PNG) and `/SVGimage/{dfold}/{file}` (SVG) — plain
  GET, no auth. SVG listing previews are `.jpg` renders; the real file is the
  `.svg` at the same path.
- Search: upstream native search is dead (`/?s=` → 404 page); site search is
  Google Custom Search. Our search indexes brands we have fetched.
- Findings were verified live against upstream pages (see
  "Verification status" below); parser fixtures in `tests/fixtures.py`
  mirror the upstream markup shapes.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Backend language |
| FastAPI 0.165.1 | API framework |
| httpx 0.28.1 | Upstream HTTP client |
| SQLite | Catalog + file cache |
| Vue 3.5 + Vite 8 | Frontend framework + build |
| Element Plus 2.14.9 | Frontend UI components |
| pytest | Backend testing |

## Installation

### Requirements

- Python 3.12+
- pip
- Node.js + npm (for the Vue frontend build)
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/raihan-rifat07/LogosWorldAPI.git
cd LogosWorldAPI
```

### 2. Create a Virtual Environment and Install Python Dependencies

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

### 3. Build the Frontend

```bash
cd frontend && npm ci && npm run build && cd ..
```

### 4. Start the Server

```bash
ADMIN_PASSWORD=<set-a-strong-password> .venv/bin/uvicorn logosworld.app:app --host 127.0.0.1 --port 8000
# open http://127.0.0.1:8000  — /api/health should return healthy
# (without the frontend build, the local static/ fallback is served if present)
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `ADMIN_PASSWORD` | _(none)_ | Admin password. Without it the admin panel is disabled (login returns 503 `admin_disabled`) |
| `PORT` | `8000` | Application port |

Proxy variables (`https_proxy` / `HTTPS_PROXY` / `http_proxy` / `all_proxy`)
are respected by the upstream client when set.

> **Production:** Always set a strong `ADMIN_PASSWORD`. There is no default password anywhere in the code.

## Project Structure

```text
LogosWorldAPI/
├── logosworld/
│   ├── app.py        # FastAPI app, routes, SPA serving
│   ├── catalog.py    # Catalog service (index, top/new, categories)
│   ├── scraper.py    # Upstream HTML scraping (polite, cached)
│   ├── upstream.py   # Upstream HTTP client
│   ├── cache.py      # SQLite cache
│   ├── gallery_shim.py  # MoeGallery-compatible API shim
│   └── admin.py      # Admin auth + admin endpoints
│
├── frontend/         # Vue 3.5 + Vite + Element Plus UI (source)
│   ├── src/
│   │   ├── api/          # API clients (admin, gallery, client)
│   │   ├── components/   # Cards, overlays, masonry, dialogs
│   │   ├── layouts/      # Public + admin layouts
│   │   ├── router/       # Routes + preload
│   │   ├── stores/       # Theme store
│   │   ├── styles/       # Global + admin CSS
│   │   ├── utils/        # Helpers (favorites, share, urls, ...)
│   │   └── views/        # Home, Gallery, Search, admin pages, ...
│   ├── public/
│   │   ├── logo.svg      # Own hand-written logo (favicon)
│   │   ├── hero/         # Hero background images (Pixabay sources, see hero/README.md)
│   │   └── placeholder/  # Neutral loading placeholders (no text)
│   ├── package.json
│   └── vite.config.js
│
├── tests/
│   ├── test_api.py
│   ├── test_admin.py
│   ├── test_moe.py
│   ├── test_scraper.py
│   ├── test_live.py    # Live smoke, needs LOGOSWORLD_LIVE=1 + network
│   └── conftest.py
│
├── MoeGallery-LICENSE  # MIT license for the MoeGallery UI code
├── requirements.txt
├── render.yaml
└── README.md
```

## UI

The web UI is the **full MoeGallery frontend** (Vue 3.5 + Vite + Element Plus),
copied from the MIT-licensed repo with the user's approval (it's his friend's
project) and adapted only in its data layer to run on the real logo catalogue:
`frontend/` (source) → built to `frontend/dist/`, served by FastAPI as the
main UI with an SPA fallback; `/api/*` stays intact.

UI based on [MoeGallery](https://github.com/violetaini/MoeGallery) — MIT
License, Copyright (c) 2026 violetaini (see `MoeGallery-LICENSE`). Routes:
`/` hero slideshow (TOP LOGOS, 5.6 s auto-advance, filmstrip rail),
`/gallery` (category/letter/sort toolbar + justified masonry + infinite
scroll), `/images/:id` brand detail (Moe detail modal + a PNG/SVG download
picker added for logos — file list + sizes from the real brand record),
`/works` categories, `/characters` brand index, `/tags` ratings,
`/search`, `/login` + `/admin` (real admin, see above). The light theme is
MoeGallery's own (light-only).

What was NOT copied over: MoeGallery's backend (its FastAPI + MySQL admin,
upload, shares, update center) — our backend is the FastAPI BFF in
`logosworld/`. Admin upload/import/share pages have no equivalent here and
were removed from the admin nav (see above).

### English UI + floating header + own logo (2026-12-04, local only)

- **All user-facing text is English now.** Every Chinese label from the
  MoeGallery original was translated in `frontend/src` (nav, admin, buttons,
  empty states, toasts, placeholders, hero/gallery/modal/search, date/number
  formats now use `toLocaleString('en-US')`). Code comments and variable
  names were not touched; a re-scan finds 0 CJK characters in `src/`.
- **Floating pill header** (`PublicLayout.vue` + `styles/global.css`): the
  header is `position: fixed`, 12px from the top, centered,
  `width: min(1280px, calc(100% - 24px))`, `border-radius: 20px`, glass +
  blur + soft shadow; it stays floating while scrolling. Content top padding
  compensates (110px desktop, 96px at 901–1100px, 250px ≤900px) so the
  header never covers content.
- **Own logo:** the MoeGallery anime avatar (`public/avatar.webp`) is gone.
  Brand icon is now a fresh hand-written `public/logo.svg` — rounded-square
  gradient (pink `#ff6fa3` → periwinkle `#6f87ff`) with a white abstract
  layered-globe mark; no other site's logo/image is copied or hotlinked.
  Favicon is `/logo.svg` (`index.html`); old `favicon.png`/`favicon.ico`
  deleted. The loading placeholders (`public/placeholder/*.webp`, which
  carried baked-in Japanese text) were replaced with fresh neutral
  gradient+globe images with no text.

## Deployment

Not deployed yet. `render.yaml` is included — build command installs
Python deps **and** builds the Vue frontend
(`pip install -r requirements.txt && npm --prefix frontend ci && npm --prefix frontend run build`),
start command `uvicorn logosworld.app:app --host 0.0.0.0 --port $PORT`.
Set `ADMIN_PASSWORD` in the Render dashboard (Environment → Add Variable) —
Render can generate a value for it (see `render.yaml`); without it the admin
panel is disabled. Note: the SQLite cache lives under `data/`; on Render free
tier without a disk it resets on redeploy (cache rebuilds itself from
upstream, just slower on first hits). The frontend build needs Node on Render
(Render's Python environment ships Node/npm; if a future Render image drops
it, the build step is the first thing to check).

Checked 2026-12-05: `https://logosworldapi.onrender.com` returns 404
`x-render-routing: no-server` — no live service exists at that URL yet.

### Deployment Steps (when ready)

1. Push the project to GitHub.
2. Create a new Render Web Service.
3. Connect the repository.
4. Configure the build and start commands (or use the included `render.yaml` Blueprint).
5. Add `ADMIN_PASSWORD` as an environment variable.
6. Deploy the service.
7. Test `/api/health`, the homepage, search, download, and admin login.

## Testing

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests/ -q --ignore=tests/test_live.py
# live smoke (needs network): LOGOSWORLD_LIVE=1 .venv/bin/python -m pytest tests/test_live.py -q
```

## Verification status (2026-12-04, this VM)

- pytest unit: **41/41 pass** (17 original + 10 Moe shim + 12 admin +
  1 real-thumb-dims + 1 concurrent-index regression).
  `tests/test_live.py` (LOGOSWORLD_LIVE=1): **3/3 pass** —
  `/api/brand/apple` → 48 PNG + 12 SVG; PNG download → 200, 7,170 bytes,
  real PNG magic bytes + `Content-Disposition: attachment` +
  `X-Trademark-Notice`; `/api/search?q=apple` finds Apple. SVG download also
  verified by hand: 200, 5,104 bytes, real `<svg`, `image/svg+xml`.
  `/api/category/technology` page 1 → 48 brands, 6 pages; page 2 → 14 brands;
  bad brand/file → 404.
- Frontend build: `npm run build` **passes** (Vite, ~3 s).
- Playwright UI check (desktop 1920 + mobile 390, script removed in the
  2026-12-05 cleanup — results below are from the 2026-12-04 run):
  **PLAYWRIGHT OK** — **0 JS page errors, 0 horizontal overflow** on every
  page; home 11 hero thumbs ("Logos World"), gallery 48 cards / 213 total,
  works 41 cards, search "apple" → 1 card (Apple — only Apple matches in
  the current 213-brand index), detail modal Apple 48 PNG + 12 SVG rows
  with real `/api/download/…` hrefs, preview image loads (naturalWidth
  700), Esc closes; mobile modal ZTE 10 download rows. Admin: wrong
  password shows an error (the single console 401 is that expected failed
  login), correct password opens the dashboard (32 cached brands, 213
  indexed, 135 files, 608.9 KB, upstream 正常), hide → 已隐藏 / unhide →
  可见, featured add/remove works.
- Bugs found + fixed during this verification round (all covered by tests):
  cache thread-safety (shared sqlite connection corrupted the brand index
  112 → 4 rows under concurrent gallery/media writes; now RLock + atomic
  `update_json`, regression test included); `/media` is now a caching proxy
  instead of a 307 redirect (upstream thumbs failed to load in sandboxed
  browsers); file downloads use a separate 0.25 s throttle so a gallery
  load no longer starves the API behind the 1 req/s HTML throttle; real
  thumb dimensions parsed from upstream filenames (masonry no longer
  overlaps wide logos); nav search needed a `v-model` (typed text was
  dropped); test stub bytes once poisoned the live media cache
  (`/media/apple` served 15 B of FAKEPNG — row deleted, tests now use a tmp
  cache for `_cache` too); missing `created_at` showed 1/1/1970 in the
  detail modal (now "未知"); loaded gallery cards now use a white surface
  so the anime loading placeholder doesn't show through transparent logos.

## Unverified / known limits

- Real in-browser image rendering in this VM's Chromium is slow (egress
  proxy; upstream calls take seconds), so first-load thumbs arrive late;
  warm cache (7 d file TTL) makes repeat loads fast.
- Category slugs beyond the 41 footer-discovered ones; per-brand data for
  brands other than Apple is fetched on demand, not pre-verified.
- Some upstream listing titles are verbose (e.g. "EE Logo (Everything
  Everywhere Logo), symbol, meaning, history, PNG, brand") — shown as-is.
- Render deploy + live URL check not done (local only). Checked 2026-12-05:
  no live service exists at `logosworldapi.onrender.com` yet.

## Security Considerations

- No default admin password exists anywhere in the code.
- Passwords are hashed with PBKDF2-HMAC-SHA256 and stored in SQLite; never logged.
- Login issues an HMAC-signed HttpOnly cookie (12 h), rate-limited to 5 attempts/min/IP.
- Downloads never serve a guessed path — 404 for unknown files.
- Upstream scraping is polite (≤1 req/s) and respects robots.txt.
- Production deployments should use a strong `ADMIN_PASSWORD` and persistent storage for `data/`.

## Legal & Attribution

LogosWorldAPI is an independent implementation intended for informational/reference purposes.

It is not affiliated with, endorsed by, or officially connected to logos-world.net or any brand whose logo it serves.

The application accesses publicly available upstream data. Users are responsible for complying with applicable laws, upstream website terms, and trademark restrictions.

The MoeGallery UI code is used under its MIT license — Copyright (c) 2026 violetaini, see `MoeGallery-LICENSE`. Its backend was not copied; the backend here is original.

## Contributing

Contributions, bug reports, and technical suggestions are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Run the tests.
5. Submit a pull request with a clear description.

## License
Copyright (C) 2026 Raihan A. (raihan-rifat07).
Licensed under the GNU Affero General Public License v3.0 (AGPL-3.0). See LICENSE for the full text.

The MoeGallery UI parts are MIT-licensed (see `MoeGallery-LICENSE`).

---

<p align="center">
  <strong>LogosWorldAPI</strong>
  <br>
  Unofficial reference API + web UI for logos-world.net.
  <br><br>
  <a href="https://github.com/raihan-rifat07/LogosWorldAPI">GitHub Repository</a>
  <br>
  <sub>Built with FastAPI · SQLite · Vue 3 + Vite</sub>
</p>
