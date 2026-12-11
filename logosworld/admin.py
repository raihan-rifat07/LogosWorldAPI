"""Single-admin auth + admin data. Standard library only.

- One admin. The password comes from the ADMIN_PASSWORD env var on first
  use (hashed with PBKDF2-HMAC-SHA256 and stored in SQLite); afterwards it
  can be changed from the admin panel. With no env var and no stored hash
  the admin is disabled — there is intentionally no default password
  anywhere in the code.
- Sessions are HMAC-signed tokens (stdlib hmac + secrets, 12 h expiry)
  carried in an HttpOnly cookie. Passwords are never logged.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

COOKIE_NAME = "lw_admin"
SESSION_TTL = 12 * 3600
LOGIN_LIMIT = 5  # login attempts per minute per IP
ADMIN_USER = "admin"
# Admin state is permanent: a 365-day TTL silently reverted a changed
# password to the env password and dropped hidden/featured lists.
_HASH_TTL = None


class AdminDisabled(Exception):
    pass


class AdminAuthError(Exception):
    pass


_store: dict = {"cache": None, "catalog": None}


def init_admin(cache, catalog) -> None:
    _store["cache"] = cache
    _store["catalog"] = catalog


def _cache():
    return _store["cache"]


def _catalog():
    return _store["catalog"]


# ------------------------------------------------------------ password
def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return ("pbkdf2$200000$"
            f"{base64.b64encode(salt).decode()}"
            f"${base64.b64encode(dk).decode()}")


def _verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt_b64, hash_b64 = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 base64.b64decode(salt_b64), int(iters))
        return hmac.compare_digest(base64.b64encode(dk).decode(), hash_b64)
    except Exception:
        return False


def _stored_hash() -> str | None:
    return _cache().get("admin:pwhash")


def admin_enabled() -> bool:
    return _stored_hash() is not None or bool(os.environ.get("ADMIN_PASSWORD"))


def _ensure_hash_from_env() -> str | None:
    stored = _stored_hash()
    if stored:
        return stored
    env = os.environ.get("ADMIN_PASSWORD")
    if not env:
        return None
    hashed = _hash_password(env)
    _cache().set("admin:pwhash", hashed, ttl=_HASH_TTL)
    return hashed


def verify_login(password) -> bool:
    if not isinstance(password, str) or not password:
        return False
    stored = _ensure_hash_from_env()
    if not stored:
        return False
    return _verify_password(password, stored)


def change_password(current: str, new: str) -> None:
    stored = _ensure_hash_from_env()
    if not stored or not _verify_password(current, stored):
        raise AdminAuthError("current password is incorrect")
    if len(new) < 8:
        raise ValueError("new password must be at least 8 characters")
    _cache().set("admin:pwhash", _hash_password(new), ttl=_HASH_TTL)


# ------------------------------------------------------------ sessions
def _secret() -> str:
    secret = _cache().get("admin:secret")
    if not secret:
        secret = secrets.token_hex(32)
        _cache().set("admin:secret", secret, ttl=_HASH_TTL)
    return secret


def make_token() -> str:
    exp = int(time.time()) + SESSION_TTL
    payload = base64.urlsafe_b64encode(
        json.dumps({"u": ADMIN_USER, "exp": exp}).encode()).decode().rstrip("=")
    sig = hmac.new(_secret().encode(), payload.encode(),
                   hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def verify_token(token) -> bool:
    if not isinstance(token, str) or "." not in token:
        return False
    try:
        payload, sig = token.split(".", 1)
        expected = hmac.new(_secret().encode(), payload.encode(),
                            hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return False
        data = json.loads(base64.urlsafe_b64decode(
            payload + "=" * (-len(payload) % 4)))
        return data.get("u") == ADMIN_USER and int(data["exp"]) > time.time()
    except Exception:
        return False


# ------------------------------------------------------------ login rate limit
_attempts: dict[str, list[float]] = {}


def login_allowed(ip: str) -> bool:
    now = time.monotonic()
    if len(_attempts) > 10_000:  # bound memory: drop expired IPs
        for stale in [k for k, v in _attempts.items()
                      if not v or now - v[-1] >= 60]:
            del _attempts[stale]
    hits = [t for t in _attempts.get(ip, []) if now - t < 60]
    if len(hits) >= LOGIN_LIMIT:
        return False
    hits.append(now)
    _attempts[ip] = hits
    return True


def reset_login_attempts() -> None:
    _attempts.clear()


# ------------------------------------------------------------ admin data
def get_hidden() -> list[str]:
    return list(_cache().get("admin:hidden") or [])


def set_hidden(slug: str, hidden: bool) -> list[str]:
    slug = str(slug).strip().lower()

    def _apply(slugs):
        slugs = [s for s in (slugs or []) if s != slug]
        if hidden:
            slugs.append(slug)
        return slugs

    return _cache().update_json("admin:hidden", [], _apply, ttl=_HASH_TTL)


def get_featured() -> list[str]:
    return list(_cache().get("admin:featured") or [])


def set_featured(slugs) -> list[str]:
    clean = []
    for s in slugs or []:
        if isinstance(s, str) and s.strip():
            s = s.strip().lower()
            if s not in clean:
                clean.append(s)
    _cache().set("admin:featured", clean, ttl=_HASH_TTL)
    return clean


def clear_cache(scope: str) -> dict:
    cache = _cache()
    cleared: dict[str, int] = {}
    if scope in ("brands", "all"):
        n = 0
        for prefix in ("brand:", "category:", "moe:"):
            n += cache.delete_prefix(prefix)
        for key in ("home", "index"):  # exact keys, not prefixes
            cache.delete(key)
            n += 1
        cleared["brands"] = n
    if scope in ("files", "all"):
        cleared["files"] = cache.delete_prefix("file:")
    return cleared


def stats() -> dict:
    cache = _cache()
    catalog = _catalog()
    upstream = catalog.upstream
    counts = cache.counts()
    files = cache.file_stats()
    from datetime import datetime, timezone

    def _iso(ts):
        if not ts:
            return None
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()

    last = {"ok": getattr(upstream, "last_error", None) is None,
            "ok_at": _iso(getattr(upstream, "last_ok_at", None)),
            "error": getattr(upstream, "last_error", None),
            "error_at": _iso(getattr(upstream, "last_error_at", None))}
    # Dashboard reads `.at` (most recent upstream activity, either kind).
    stamps = [s for s in (getattr(upstream, "last_ok_at", None),
                          getattr(upstream, "last_error_at", None)) if s]
    last["at"] = _iso(max(stamps)) if stamps else None
    return {
        "cached_brands": counts["brands"],
        "indexed_brands": catalog.index_size(),
        "file_cache": files,
        "last_upstream": last,
    }
