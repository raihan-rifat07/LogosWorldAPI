"""API + service tests. Unit tests use fixture HTML / stub upstream only
(no live network). Live-upstream smoke tests are in test_live.py and are
skipped unless LOGOSWORLD_LIVE=1."""

import pytest
from fastapi.testclient import TestClient

from logosworld.app import app
from logosworld.cache import Cache
from logosworld.catalog import Catalog, SEARCH_NOTE, TRADEMARK_NOTE
from logosworld.scraper import parse_brand_page, parse_file_list

client = TestClient(app)


def test_health_no_upstream_call():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "healthy"
    assert body["version"] == "1.0.0"
    assert body["upstream"] == "logos-world.net"
    assert "cache" in body and "indexed_brands" in body


def test_unknown_route_is_static_404():
    # unknown API brand -> 404 JSON (upstream stub would 404; here the real
    # client is not hit because the route does not exist)
    r = client.get("/api/nope")
    assert r.status_code == 404


def test_rate_limit_headers():
    # 60/min/IP: hammer health 61 times quickly — health is cheap; the 61st
    # must be 429. Use a fresh client IP via header? TestClient uses one IP.
    for _ in range(61):
        r = client.get("/api/health")
    assert r.status_code == 429
    assert r.headers.get("Retry-After") == "60"


class StubUpstream:
    """Returns evidence HTML for the exact calls Catalog.brand makes."""

    def __init__(self, files):
        self.files = files

    def get(self, path):
        if path == "/apple-logo/":
            return self.files["brand"]
        raise AssertionError(f"unexpected GET {path}")

    def post_form(self, path, data):
        assert data["dfold"] in ("Apple", "Apple_281123")
        assert data["post_id"] == "944"
        if path == "/allpng/":
            return self.files["png"]
        if path == "/allsvg/":
            return self.files["svg"]
        raise AssertionError(f"unexpected POST {path}")

    def get_bytes(self, url):
        if url.endswith("Apple-Logo-PNG1.png"):
            return b"\x89PNG\r\n\x1a\nFAKEPNG", "image/png"
        raise AssertionError(f"unexpected bytes GET {url}")


@pytest.fixture()
def catalog_with_stub(tmp_path):
    from pathlib import Path
    ev = Path.home() / "workspace" / ".logosworld-rea" / "evidence"
    files = {
        "brand": (ev / "apple_logo.html").read_text(errors="ignore"),
        "png": (ev / "apple_png_resp.bin").read_text(errors="ignore"),
        "svg": (ev / "apple_svg_resp.bin").read_text(errors="ignore"),
    }
    cache = Cache(tmp_path / "c.sqlite3")
    return Catalog(cache, StubUpstream(files))


def test_catalog_brand_from_fixtures(catalog_with_stub):
    brand = catalog_with_stub.brand("apple")
    assert brand["name"] == "Apple"
    assert len(brand["png"]["files"]) == 48
    assert len(brand["svg"]["files"]) == 12
    assert brand["trademark_notice"] == TRADEMARK_NOTE
    # second call comes from cache (stub would raise on unexpected calls)
    again = catalog_with_stub.brand("apple")
    assert again["png"]["files"][0]["file"] == "Apple-Logo-PNG1.png"


def test_catalog_download_validates_file(catalog_with_stub):
    content, ctype = catalog_with_stub.download(
        "apple", "png", "Apple-Logo-PNG1.png")
    assert content.startswith(b"\x89PNG")
    assert ctype == "image/png"
    # unknown file -> 404, never a guessed path
    from logosworld.upstream import UpstreamNotFound
    with pytest.raises(UpstreamNotFound):
        catalog_with_stub.download("apple", "png", "Nope-Logo.png")


def test_search_over_index_only(catalog_with_stub):
    catalog_with_stub.brand("apple")  # indexes Apple
    res = catalog_with_stub.search("app")
    assert res["total"] == 1
    assert res["results"][0]["slug"] == "apple"
    assert res["indexed_brands"] == 1
    assert res["note"] == SEARCH_NOTE
    assert catalog_with_stub.search("zzz")["total"] == 0
    assert catalog_with_stub.search("")["total"] == 1


def test_categories_fallback_when_upstream_down(tmp_path):
    class Down:
        def get(self, path):
            from logosworld.upstream import UpstreamUnavailable
            raise UpstreamUnavailable("down")
    from logosworld.catalog import FALLBACK_CATEGORY_NAMES
    cat = Catalog(Cache(tmp_path / "c.sqlite3"), Down())
    cats = cat.categories()
    assert len(cats) == len(FALLBACK_CATEGORY_NAMES)
    assert all(c["verified"] is False and c["slug"] is None for c in cats)
    assert cats[0]["name"] == "News"
