"""Regression tests for the QA-fix sweep (traversal, validation, clamps)."""

import pytest
from fastapi.testclient import TestClient

import logosworld.app as appmod
from logosworld.app import app
from logosworld.cache import Cache
from logosworld.catalog import Catalog, valid_slug
from logosworld.gallery_shim import list_characters, list_works, resolve_slug
from logosworld.upstream import UpstreamClient, UpstreamNotFound

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_rate():
    appmod._RATE.clear()
    yield
    appmod._RATE.clear()


def test_spa_path_traversal_blocked():
    for path in ("/..%2f..%2flogosworld%2fapp.py",
                 "/%2e%2e/%2e%2e/logosworld/app.py",
                 "/..%2f..%2fdata%2fcache.sqlite3"):
        r = client.get(path)
        assert "LogosWorldAPI — FastAPI" not in r.text
        assert "SQLite format" not in r.text


def test_huge_numeric_id_is_404_not_500():
    assert client.get("/api/images/" + "9" * 5000).status_code == 404


def test_slug_validation():
    assert valid_slug("apple")
    assert valid_slug("troy-trojans")
    for bad in ("../wp-admin", "x?az=a", "a/b", "", "..", "a b", None, 123):
        assert not valid_slug(bad)


def test_category_slug_injection_404():
    assert client.get("/api/category/x%3Faz%3Da").status_code == 404
    assert client.get("/api/brand/..%2Fwp-admin").status_code == 404


def test_letter_validation():
    assert client.get("/api/category/technology",
                      params={"letter": "ab"}).status_code == 400
    assert client.get("/api/category/technology",
                      params={"letter": "1"}).status_code == 400


def test_search_pagination_clamped():
    body = client.get("/api/search",
                      params={"page": -1, "per_page": -5}).json()
    assert body["page"] == 1 and body["per_page"] == 1
    body = client.get("/api/search", params={"per_page": 99999}).json()
    assert body["per_page"] == 100


def test_works_characters_page_size_clamped(tmp_path):
    class Down:
        def get(self, path):
            from logosworld.upstream import UpstreamUnavailable
            raise UpstreamUnavailable("down")
    catalog = Catalog(Cache(tmp_path / "c.sqlite3"), Down())
    # categories() falls back without upstream; page_size must not slice
    # negatively or return unbounded results.
    assert list_works(catalog, page_size=-1)["items"] == []
    assert list_characters(catalog, page_size=-1)["items"] == []


def test_resolve_slug_huge_digit():
    with pytest.raises(UpstreamNotFound):
        resolve_slug(type("C", (), {"cache": Cache(":memory:")})(),
                     "9" * 5000)


def test_get_bytes_rejects_offhost():
    upstream = UpstreamClient()
    with pytest.raises(UpstreamNotFound):
        upstream.get_bytes("https://169.254.169.254/latest/meta-data/")
    with pytest.raises(UpstreamNotFound):
        upstream.get_bytes("http://logos-world.net/imageup/x.png")
    upstream.close()


def test_cache_permanent_ttl(tmp_path):
    cache = Cache(tmp_path / "c.sqlite3")
    cache.set("admin:pwhash", "hash", ttl=None)
    assert cache.get("admin:pwhash") == "hash"
    cache.update_json("admin:hidden", [], lambda v: ["apple"], ttl=None)
    assert cache.get("admin:hidden") == ["apple"]


def test_oversize_body_413():
    r = client.post("/api/admin/login",
                    content=b'{"password": "' + b"x" * 70000 + b'"}',
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 413
