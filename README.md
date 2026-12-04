# LogosWorldAPI

Unofficial reference API + web UI for [logos-world.net](https://logos-world.net)
— famous brand logos (PNG & SVG), search, browse by category, download.

**Local only in this phase — no push/deploy yet.**

## Trademark note (read first)

All logos are trademarks of their respective owners. Logos-World.net is neither
endorsed by nor affiliated with any rights holder and **cannot grant any rights**
to use protected materials. This API serves logos for **informational/reference
purposes only**; use is at your own risk, and commercial use needs the rights
holder's permission. The same notice is shown in the UI on every brand page and
sent as an `X-Trademark-Notice` header on downloads. Source brand pages are
always linked. If you are a rights holder, takedowns go through
logos-world.net's DMCA page.

Upstream has **no official/public API** — this service scrapes its public HTML
(politely: ≤1 req/s, 15 s timeout, 2 retries, cached) as documented in
`~/workspace/.logosworld-rea/REAPACK.md`. It respects robots.txt (never fetches
`/wp-admin/`, `/?p=`, `/?az=`; the letter filter is applied locally, never via
`?az=`). Do not bulk-mirror the catalogue.

## Run locally

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
ADMIN_PASSWORD='a-strong-password' .venv/bin/uvicorn logosworld.app:app --host 127.0.0.1 --port 8000
# open http://127.0.0.1:8000  — /api/health should return healthy
# (without the frontend build, the legacy vanilla UI is served as fallback)
```

Deploy (Render, free tier): `render.yaml` is included — build command installs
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

## API (v1.0.0)

| Endpoint | Notes |
|---|---|
| `GET /api/health` | No upstream call. `{status, version, upstream, cache, indexed_brands, uptime_s}` |
| `GET /api/categories` | 41 categories discovered from the home-page footer (all verified) |
| `GET /api/top` / `GET /api/new` | Home TOP LOGOS / NEW LOGOS (12 each, cached 1 h) |
| `GET /api/category/{slug}?page=1&letter=` | Upstream category page, cached 24 h. `letter` filters the fetched page only (upstream `?az=` is robots-disallowed) |
| `GET /api/search?q=&category=&page=1&per_page=24` | Substring search over the **locally indexed catalogue only** — upstream has no search API. Response says so in `note` |
| `GET /api/brand/{slug}` | Brand page + PNG/SVG file lists. Apple = 48 PNG + 12 SVG |
| `GET /api/download/{slug}/{kind}/{file}` | Proxies the direct upstream file, `Content-Disposition: attachment`, `X-Trademark-Notice` header, bytes cached 7 d. 404 for unknown files — never serves a guessed path |
| `GET /api/images`, `/api/images/{id}`, `/api/works`, `/api/works/{id}`, `/api/characters`, `/api/characters/{id}` | MoeGallery-compatible shim for the Vue UI (see `logosworld/moe.py`). Works = categories, Characters = brands, Images = brands as image-like objects. `GET /api/search` also returns `images`/`works`/`characters`/`tags` for the Search view |
| `GET /media/{id}/{variant}/{version}` | 307 redirect to the brand's upstream emblem/preview image (used by the Vue image components) |
| `GET /api/settings/public`, `/api/install/status`, `/api/auth/*` | MoeGallery-compat: public settings (hero slideshow = TOP LOGOS), install always `installed: true`, auth is the admin session below |

Errors: upstream 404 → our 404; upstream 403/timeout/5xx → 502
`upstream_unavailable`. Rate limit: 60 req/min/IP on `/api/*` (429 +
`Retry-After`).

## Admin panel (real, single admin)

Open `/login` (username `admin`, password from `ADMIN_PASSWORD`). No default
password exists anywhere in the code — **without `ADMIN_PASSWORD` set, admin
login returns 503 `admin_disabled`**. Locally:

```bash
ADMIN_PASSWORD='a-strong-password' .venv/bin/uvicorn logosworld.app:app --host 127.0.0.1 --port 8000
```

Auth: password hashed with PBKDF2-HMAC-SHA256 (stdlib) and stored in SQLite;
changing it from Settings updates the stored hash. Login issues an HMAC-signed
HttpOnly cookie (12 h). Login is rate-limited to 5 attempts/min/IP (429).
Passwords are never logged.

| Endpoint (all `/api/admin/*`, cookie auth, 401 without it) | Notes |
|---|---|
| `GET /api/admin/stats` | Cached brands, indexed brands, file-cache count/size, last upstream ok/fail + time, uptime |
| `POST /api/admin/cache/clear` `{scope: brands\|files\|all}` | Clears cached brands/pages/index and/or downloaded file bytes |
| `GET/POST /api/admin/hidden` | Hidden brand slugs — hidden brands are excluded from search, gallery, top/new (public endpoints filter them) |
| `GET/POST /api/admin/featured` | Featured slugs in order — when non-empty, `/api/top` (and the home slideshow) returns them in that order instead of upstream TOP LOGOS |
| `POST /api/admin/brand/{slug}/refresh` | Force re-scrape one brand |
| `POST /api/admin/password/change` `{current, new}` | New password min 8 chars |

Admin UI (`/admin`, MoeGallery admin layout): Dashboard (stats), Brands
(list + hide/unhide + refresh), Settings (featured order, cache clear,
password change). Upload / import / share / update-center pages are **not**
applicable to this project (logos come from upstream, nothing is uploaded
here) — their nav entries were removed, not faked.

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
- Full findings: `~/workspace/.logosworld-rea/` (`REAPACK.md`, `API-SPEC.md`,
  `UI-SPEC.md`).

## UI

The web UI is the **full MoeGallery frontend** (Vue 3.5 + Vite + Element Plus),
copied from the MIT-licensed repo with the user's approval (it's his friend's
project) and adapted only in its data layer to run on the real logo catalogue:
`frontend/` (source) → built to `frontend/dist/`, served by FastAPI as the
main UI with an SPA fallback; `/api/*` stays intact. The previous vanilla UI
is kept as a rollback backup under `legacy-vanilla/` (not served).

UI based on [MoeGallery](https://github.com/violetaini/MoeGallery) — MIT
License, Copyright (c) 2026 violetaini (see `MoeGallery-LICENSE`). Routes:
`/` hero slideshow (TOP LOGOS, 5.6 s auto-advance, filmstrip rail),
`/gallery` (category/letter/sort toolbar + justified masonry + infinite
scroll), `/images/:id` brand detail (Moe detail modal + a PNG/SVG download
picker added for logos — file list + sizes from the real brand record),
`/works` categories, `/characters` brand index, `/tags` ratings,
`/search`, `/login` + `/admin` (real admin, see above). The light theme is
MoeGallery's own (light-only); the old dark vanilla theme is gone with the
old UI.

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

## Tests

```bash
.venv/bin/python -m pytest tests/ -q --ignore=tests/test_live.py
# live smoke (needs network): LOGOSWORLD_LIVE=1 .venv/bin/python -m pytest tests/test_live.py -q
.venv/bin/python tests/playwright_check.py   # desktop 1920 + mobile 390, screenshots in screenshots/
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
- Playwright (`tests/playwright_check.py`, starts its own server on
  127.0.0.1:8471): **PLAYWRIGHT OK** — desktop 1920 + mobile 390,
  **0 JS page errors, 0 horizontal overflow** on every page; home 11 hero
  thumbs ("Logos World"), gallery 48 cards / 213 total, works 41 cards,
  search "apple" → 1 card (Apple — only Apple matches in the current 213-brand
  index), detail modal Apple 48 PNG + 12 SVG rows with real
  `/api/download/…` hrefs, preview image loads (naturalWidth 700), Esc closes;
  mobile modal ZTE 10 download rows. Admin: wrong password shows an error
  (the single console 401 is that expected failed login), correct password
  opens the dashboard (32 cached brands, 213 indexed, 135 files, 608.9 KB,
  upstream 正常), hide → 已隐藏 / unhide → 可见, featured add/remove works.
  Screenshots (desktop+mobile): `screenshots/moe-home-*.png`,
  `moe-gallery-*.png`, `moe-modal-*.png`, `moe-search-desktop.png`,
  `moe-admin-login.png`, `moe-admin-dashboard.png`, `moe-admin-images.png`,
  `moe-admin-settings.png`.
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
  warm cache (7 d file TTL) makes repeat loads fast. Screenshots in this
  run show the real logos.
- Category slugs beyond the 41 footer-discovered ones; per-brand data for
  brands other than Apple is fetched on demand, not pre-verified.
- Some upstream listing titles are verbose (e.g. "EE Logo (Everything
  Everywhere Logo), symbol, meaning, history, PNG, brand") — shown as-is.
- Render deploy + live URL check not done (local only by instruction).
