"""Admin auth + admin endpoint tests (stub upstream, isolated tmp cache).

The admin store is pointed at a tmp cache/catalog per test, so nothing
touches the real data/cache.sqlite3 or the real admin password hash.
"""

import pytest
from fastapi.testclient import TestClient

import logosworld.admin as admin_mod
import logosworld.app as appmod
from conftest import StubUpstream
from logosworld.app import app
from logosworld.cache import Cache
from logosworld.catalog import Catalog

client = TestClient(app)
PASSWORD = "test-password-123"


@pytest.fixture()
def admin_env(tmp_path, monkeypatch):
    cache = Cache(tmp_path / "c.sqlite3")
    catalog = Catalog(cache, StubUpstream())
    monkeypatch.setattr(appmod, "catalog", catalog)
    admin_mod.init_admin(cache, catalog)
    admin_mod.reset_login_attempts()
    appmod._RATE.clear()
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    yield catalog
    # restore the admin store to the real app cache/catalog
    admin_mod.init_admin(appmod._cache, appmod.catalog)
    admin_mod.reset_login_attempts()


def _login(password=PASSWORD):
    return client.post("/api/admin/login", json={"password": password})


def _authed():
    r = _login()
    assert r.status_code == 200
    return r


def test_admin_disabled_without_password(tmp_path, monkeypatch):
    cache = Cache(tmp_path / "c2.sqlite3")
    catalog = Catalog(cache, StubUpstream())
    monkeypatch.setattr(appmod, "catalog", catalog)
    admin_mod.init_admin(cache, catalog)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    appmod._RATE.clear()
    r = client.post("/api/admin/login", json={"password": "whatever"})
    assert r.status_code == 503
    assert r.json()["detail"] == "admin_disabled"
    admin_mod.init_admin(appmod._cache, appmod.catalog)


def test_admin_me_requires_login(admin_env):
    assert client.get("/api/admin/me").status_code == 401
    assert client.get("/api/admin/stats").status_code == 401
    assert client.post("/api/admin/cache/clear",
                       json={"scope": "all"}).status_code == 401


def test_admin_wrong_password_401(admin_env):
    assert _login("nope-wrong").status_code == 401
    assert client.get("/api/admin/me").status_code == 401


def test_admin_login_sets_cookie_and_me(admin_env):
    r = _login()
    assert r.status_code == 200
    assert "lw_admin" in r.headers.get("set-cookie", "")
    assert "httponly" in r.headers["set-cookie"].lower()
    assert client.get("/api/admin/me").json() == {"username": "admin"}
    assert client.post("/api/admin/logout").status_code == 200
    assert client.get("/api/admin/me").status_code == 401


def test_admin_login_rate_limit(admin_env):
    for _ in range(5):
        assert _login("wrong").status_code == 401
    r = _login("wrong")
    assert r.status_code == 429
    assert r.headers.get("Retry-After") == "60"


def test_admin_stats_shape(admin_env):
    _authed()
    r = client.get("/api/admin/stats")
    assert r.status_code == 200
    body = r.json()
    assert body["cached_brands"] == 0
    assert body["indexed_brands"] == 0
    assert body["file_cache"] == {"count": 0, "bytes": 0}
    assert body["last_upstream"]["ok"] is True
    assert "uptime_s" in body and "version" in body


def test_admin_hidden_hides_from_search(admin_env):
    admin_env.brand("apple")  # indexes Apple
    _authed()
    assert client.get("/api/search", params={"q": "app"}).json()["total"] == 1
    r = client.post("/api/admin/hidden",
                    json={"slug": "apple", "hidden": True})
    assert r.status_code == 200 and r.json()["hidden"] == ["apple"]
    assert client.get("/api/admin/hidden").json() == {"hidden": ["apple"]}
    assert client.get("/api/search", params={"q": "app"}).json()["total"] == 0
    assert client.get("/api/images").json()["total"] == 0
    r = client.post("/api/admin/hidden",
                    json={"slug": "apple", "hidden": False})
    assert r.json()["hidden"] == []
    assert client.get("/api/search", params={"q": "app"}).json()["total"] == 1


def test_admin_featured_reflects_in_top(admin_env):
    _authed()
    r = client.post("/api/admin/featured", json={"featured": ["apple"]})
    assert r.status_code == 200 and r.json()["featured"] == ["apple"]
    assert client.get("/api/admin/featured").json() == {"featured": ["apple"]}
    top = client.get("/api/top").json()
    assert top["logos"][0]["slug"] == "apple"
    assert top["logos"][0]["name"] == "Apple"


def test_admin_cache_clear(admin_env):
    admin_env.brand("apple")
    _authed()
    assert client.get("/api/admin/stats").json()["cached_brands"] == 1
    r = client.post("/api/admin/cache/clear", json={"scope": "brands"})
    assert r.status_code == 200 and r.json()["cleared"]["brands"] >= 1
    assert client.get("/api/admin/stats").json()["cached_brands"] == 0
    r = client.post("/api/admin/cache/clear", json={"scope": "bogus"})
    assert r.status_code == 400


def test_admin_brand_refresh(admin_env):
    _authed()
    r = client.post("/api/admin/brand/apple/refresh")
    assert r.status_code == 200
    assert r.json()["name"] == "Apple"
    assert len(r.json()["png"]["files"]) == 48


def test_admin_password_change(admin_env):
    _authed()
    r = client.post("/api/admin/password/change",
                    json={"current": "wrong", "new": "new-password-456"})
    assert r.status_code == 401
    r = client.post("/api/admin/password/change",
                    json={"current": PASSWORD, "new": "short"})
    assert r.status_code == 400
    r = client.post("/api/admin/password/change",
                    json={"current": PASSWORD, "new": "new-password-456"})
    assert r.status_code == 200
    client.post("/api/admin/logout")
    assert _login(PASSWORD).status_code == 401
    assert _login("new-password-456").status_code == 200


def test_moe_auth_login_compat(admin_env):
    r = client.post("/api/auth/login",
                    json={"username": "admin", "password": PASSWORD})
    assert r.status_code == 200
    assert r.json()["username"] == "admin"
    assert r.json()["password_change_required"] is False
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/login",
                       json={"username": "admin",
                             "password": "wrong"}).status_code == 401
