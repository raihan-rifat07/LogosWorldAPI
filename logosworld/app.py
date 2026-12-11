"""LogosWorldAPI — FastAPI BFF over logos-world.net (unofficial, reference use).

Local only. No push/deploy in this phase. See README.md for the trademark note.
"""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from . import admin as admin_mod
from . import gallery_shim
from .cache import DAY, Cache
from .catalog import TRADEMARK_NOTE, Catalog
from .upstream import UpstreamClient, UpstreamNotFound, UpstreamUnavailable

VERSION = "1.0.0"
STARTED = time.time()
BASE_DIR = Path(__file__).resolve().parent.parent
# Vercel's function filesystem is read-only outside /tmp (and data/ is
# gitignored, so it isn't even present there). Let the cache dir be
# overridden, and fall back to /tmp when the default isn't writable —
# otherwise the import itself crashes (sqlite3 can't open the DB file).
DATA_DIR = Path(os.environ.get("LOGOSWORLD_DATA_DIR", BASE_DIR / "data"))
try:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    _probe = DATA_DIR / ".write-test"
    _probe.touch()
    _probe.unlink()
except OSError:
    DATA_DIR = Path(tempfile.gettempdir()) / "logosworld-data"
    DATA_DIR.mkdir(parents=True, exist_ok=True)

_cache = Cache(DATA_DIR / "cache.sqlite3")
_upstream = UpstreamClient()
catalog = Catalog(_cache, _upstream)
admin_mod.init_admin(_cache, catalog)

app = FastAPI(title="LogosWorldAPI", version=VERSION,
              description="Unofficial reference API for logos-world.net. "
              "All logos are trademarks of their respective owners; "
              "informational use only, no rights granted.")

# ------------------------------------------------------------ rate limit
_RATE: dict[str, list[float]] = {}
RATE_LIMIT = 60  # requests per minute per IP on /api/*


MAX_BODY_BYTES = 64 * 1024  # admin/login JSON payloads are tiny


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        # Reject oversize bodies before Starlette buffers/parses them.
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse({"detail": "payload_too_large"},
                                status_code=413)
        ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        if len(_RATE) > 10_000:  # bound memory: drop expired IPs
            for stale in [k for k, v in _RATE.items()
                          if not v or now - v[-1] >= 60]:
                del _RATE[stale]
        hits = [t for t in _RATE.get(ip, []) if now - t < 60]
        if len(hits) >= RATE_LIMIT:
            return JSONResponse(
                {"detail": "rate_limited", "retry_after": 60}, status_code=429,
                headers={"Retry-After": "60"})
        hits.append(now)
        _RATE[ip] = hits
    return await call_next(request)


@app.exception_handler(UpstreamNotFound)
async def _not_found(_: Request, exc: UpstreamNotFound):
    return JSONResponse({"detail": "not_found", "slug": str(exc)}, status_code=404)


@app.exception_handler(UpstreamUnavailable)
async def _unavailable(_: Request, exc: UpstreamUnavailable):
    return JSONResponse(
        {"detail": "upstream_unavailable", "error": str(exc),
         "retry_after": exc.retry_after}, status_code=502,
        headers={"Retry-After": str(exc.retry_after)})


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "version": VERSION,
        "upstream": "logos-world.net",
        "cache": _cache.counts(),
        "indexed_brands": catalog.index_size(),
        "uptime_s": round(time.time() - STARTED, 1),
    }


@app.get("/api/categories")
def categories():
    return {"categories": catalog.categories(),
            "trademark_notice": TRADEMARK_NOTE}


@app.get("/api/top")
def top():
    return {"logos": catalog.top()}


@app.get("/api/new")
def new():
    return {"logos": catalog.new()}


@app.get("/api/category/{slug}")
def category(slug: str, page: int = 1, letter: str | None = None):
    if letter is not None and letter != "" and not (
            len(letter) == 1 and letter.isalpha()):
        raise HTTPException(status_code=400,
                            detail="letter must be a single letter")
    return catalog.category(slug, page=page, letter=letter or None)


@app.get("/api/search")
def search(q: str = "", category: str | None = None, page: int = 1,
           per_page: int = 24):
    page = max(1, page)
    per_page = min(max(1, per_page), 100)
    base = catalog.search(q, category=category, page=page, per_page=per_page)
    # MoeGallery Search view shape (images/works/characters/tags) alongside
    # the original keys, so old clients keep working.
    return gallery_shim.search_moe(catalog, q, base=base)


@app.get("/api/brand/{slug}")
def brand(slug: str):
    return catalog.brand(slug)


@app.get("/api/download/{slug}/{kind}/{filename}")
def download(slug: str, kind: str, filename: str):
    content, ctype = catalog.download(slug, kind, filename)
    # Filename comes from the upstream listing; never let it break out of
    # the quoted header value.
    safe_name = filename.replace('"', "").replace("\r", "").replace("\n", "")
    headers = {
        "Content-Disposition": f'attachment; filename="{safe_name}"',
        "X-Trademark-Notice": TRADEMARK_NOTE,
        "Cache-Control": "public, max-age=604800",
    }
    return Response(content=content, media_type=ctype, headers=headers)


# ------------------------------------------------------------ MoeGallery shim
# The copied MoeGallery Vue frontend talks to Moe's own API. These routes
# adapt our real logo data to the shapes it expects (see logosworld/gallery_shim.py).

@app.get("/api/images")
def moe_images(page: int = 1, page_size: int = 48, sort: str = "latest",
               work_id: str | None = None, character_id: str | None = None,
               rating: str | None = None, orientation: str | None = None,
               q: str | None = None, random_seed: str | None = None):
    return gallery_shim.list_images(catalog, page=page, page_size=page_size, sort=sort,
                           work_id=work_id, character_id=character_id,
                           rating=rating, orientation=orientation, q=q,
                           random_seed=random_seed)


@app.get("/api/images/{ident}")
def moe_image(ident: str):
    return gallery_shim.get_image(catalog, ident)


@app.post("/api/images/{ident}/view")
def moe_track_view(ident: str):
    # No server-side view tracking for logos; return the image unchanged.
    return gallery_shim.get_image(catalog, ident)


@app.post("/api/images/{ident}/favorite")
def moe_favorite(ident: str):
    # Favourites live in the browser (localStorage); server returns the
    # image unchanged.
    return gallery_shim.get_image(catalog, ident)


@app.delete("/api/images/{ident}/favorite")
def moe_unfavorite(ident: str):
    return gallery_shim.get_image(catalog, ident)


@app.get("/api/works")
def moe_works(q: str = "", page: int = 1, page_size: int = 48):
    return gallery_shim.list_works(catalog, q=q, page=page, page_size=page_size)


@app.get("/api/works/{slug}")
def moe_work(slug: str):
    return gallery_shim.get_work(catalog, slug)


@app.get("/api/characters")
def moe_characters(q: str = "", work_id: str | None = None,
                   page: int = 1, page_size: int = 48):
    return gallery_shim.list_characters(catalog, q=q, work_id=work_id,
                               page=page, page_size=page_size)


@app.get("/api/characters/{ident}")
def moe_character(ident: str):
    return gallery_shim.get_character(catalog, ident)


@app.get("/api/settings/public")
def moe_public_settings():
    return gallery_shim.public_settings(catalog)


@app.get("/api/install/status")
def moe_install_status():
    return {"installed": True, "restart_required": False}


@app.get("/api/auth/config")
def moe_auth_config():
    return {"mode": "password"}


@app.get("/api/auth/me")
def moe_auth_me(request: Request):
    if not _admin_user(request):
        return JSONResponse({"detail": "not authenticated"}, status_code=401)
    return {"username": "admin", "nickname": "Admin", "avatar_image": None}


def _do_login(request: Request, payload: dict):
    ip = request.client.host if request.client else "unknown"
    if not admin_mod.login_allowed(ip):
        return JSONResponse({"detail": "too many login attempts",
                             "retry_after": 60}, status_code=429,
                            headers={"Retry-After": "60"})
    if not admin_mod.admin_enabled():
        return JSONResponse(
            {"detail": "admin_disabled",
             "hint": "set the ADMIN_PASSWORD environment variable"},
            status_code=503)
    if not admin_mod.verify_login(payload.get("password")):
        return JSONResponse({"detail": "invalid password"}, status_code=401)
    return None


def _set_session_cookie(resp, request: Request):
    resp.set_cookie(admin_mod.COOKIE_NAME, admin_mod.make_token(),
                    httponly=True, samesite="lax",
                    secure=request.url.scheme == "https",
                    max_age=admin_mod.SESSION_TTL, path="/")
    return resp


@app.post("/api/admin/login")
def admin_login(request: Request, payload: dict):
    failed = _do_login(request, payload)
    if failed is not None:
        return failed
    return _set_session_cookie(JSONResponse({"username": "admin"}), request)


@app.post("/api/auth/login")
def moe_auth_login(request: Request, payload: dict):
    failed = _do_login(request, payload)
    if failed is not None:
        return failed
    resp = JSONResponse({
        "access_token": "", "username": "admin", "nickname": "Admin",
        "expires_in": admin_mod.SESSION_TTL, "avatar_image": None,
        "password_change_required": False})
    return _set_session_cookie(resp, request)


@app.post("/api/admin/logout")
def admin_logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(admin_mod.COOKIE_NAME, path="/")
    return resp


@app.post("/api/auth/logout")
def moe_auth_logout():
    return admin_logout()


@app.get("/api/shares/{token}")
def moe_share(token: str):
    return JSONResponse({"detail": "shares are not supported"}, status_code=404)


@app.get("/media/{ident}/{variant}/{version}")
def moe_media(ident: str, variant: str, version: str):
    if variant not in ("preview", "thumbnail", "original") \
            or not version.isdigit():
        raise HTTPException(status_code=404, detail="media not found")
    # Proxy the bytes (cached 7 d) instead of redirecting: the Vue image
    # components load thumbs through here, and a 307 to upstream fails in
    # sandboxed browsers whose egress proxy blocks the upstream host.
    try:
        slug = gallery_shim.resolve_slug(catalog, ident)
    except UpstreamNotFound:
        raise HTTPException(status_code=404, detail="media not found")
    target = gallery_shim.media_target(catalog, ident, variant)
    if not target:
        raise HTTPException(status_code=404, detail="media not found")
    key = f"file:media:{slug}"
    cached = _cache.get_file(key)
    if cached is not None:
        content, ctype = cached
    else:
        content, ctype = catalog.download_media(target)
        _cache.set_file(key, content, ctype, ttl=7 * DAY)
    return Response(content=content, media_type=ctype,
                    headers={"Cache-Control": "public, max-age=604800"})


# ------------------------------------------------------------ admin API
def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _admin_user(request: Request):
    token = request.cookies.get(admin_mod.COOKIE_NAME)
    if token and admin_mod.verify_token(token):
        return admin_mod.ADMIN_USER
    return None


def _require_admin(request: Request) -> None:
    if not _admin_user(request):
        raise HTTPException(status_code=401, detail="admin login required")


@app.get("/api/admin/me")
def admin_me(request: Request):
    _require_admin(request)
    return {"username": "admin"}


@app.get("/api/admin/stats")
def admin_stats(request: Request):
    _require_admin(request)
    out = admin_mod.stats()
    out["uptime_s"] = round(time.time() - STARTED, 1)
    out["version"] = VERSION
    return out


@app.post("/api/admin/cache/clear")
def admin_cache_clear(request: Request, payload: dict):
    _require_admin(request)
    scope = payload.get("scope", "all")
    if scope not in ("brands", "files", "all"):
        raise HTTPException(status_code=400, detail="bad scope")
    return {"cleared": admin_mod.clear_cache(scope)}


@app.get("/api/admin/hidden")
def admin_hidden_list(request: Request):
    _require_admin(request)
    return {"hidden": admin_mod.get_hidden()}


@app.post("/api/admin/hidden")
def admin_hidden_set(request: Request, payload: dict):
    _require_admin(request)
    slug = payload.get("slug")
    if not isinstance(slug, str) or not catalog.valid_slug(slug):
        raise HTTPException(status_code=400, detail="invalid slug")
    if not isinstance(payload.get("hidden"), bool):
        raise HTTPException(status_code=400, detail="hidden must be a boolean")
    return {"hidden": admin_mod.set_hidden(slug, payload["hidden"])}


@app.get("/api/admin/featured")
def admin_featured_list(request: Request):
    _require_admin(request)
    return {"featured": admin_mod.get_featured()}


@app.post("/api/admin/featured")
def admin_featured_set(request: Request, payload: dict):
    _require_admin(request)
    featured = payload.get("featured")
    if not isinstance(featured, list) or len(featured) > 50 or not all(
            isinstance(s, str) and catalog.valid_slug(s) for s in featured):
        raise HTTPException(
            status_code=400,
            detail="featured must be a list of at most 50 valid slugs")
    return {"featured": admin_mod.set_featured(featured)}


@app.post("/api/admin/brand/{slug}/refresh")
def admin_brand_refresh(request: Request, slug: str):
    _require_admin(request)
    _cache.delete(f"brand:{slug.strip().lower()}")
    return catalog.brand(slug)


@app.post("/api/admin/password/change")
def admin_password_change(request: Request, payload: dict):
    _require_admin(request)
    if not isinstance(payload.get("current"), str) \
            or not isinstance(payload.get("new"), str):
        raise HTTPException(status_code=400,
                            detail="current and new must be strings")
    try:
        admin_mod.change_password(payload["current"], payload["new"])
    except admin_mod.AdminAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True}


# ------------------------------------------------------------ frontend (Vue SPA)
# Vue dist when built, otherwise the local static/ fallback (not tracked).
DIST_DIR = BASE_DIR / "frontend" / "dist"
STATIC_DIR = BASE_DIR / "static"


@app.get("/{full_path:path}")
def spa(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse({"detail": "not found"}, status_code=404)
    root = DIST_DIR if DIST_DIR.exists() else STATIC_DIR
    if full_path:
        # Containment check: encoded ../ segments must never escape the
        # static root (that served source files and data/cache.sqlite3).
        candidate = (root / full_path).resolve()
        if candidate.is_relative_to(root.resolve()) and candidate.is_file():
            return FileResponse(candidate)
    index = root / "index.html"
    if index.exists():
        return FileResponse(index)
    return JSONResponse({"detail": "not found"}, status_code=404)
