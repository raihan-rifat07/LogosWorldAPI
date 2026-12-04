"""MoeGallery-shim endpoint tests (stub upstream only, no live network)."""

import pytest
from fastapi.testclient import TestClient

import logosworld.app as appmod
from conftest import StubUpstream
from logosworld.app import app
from logosworld.cache import Cache
from logosworld.catalog import Catalog

client = TestClient(app)


@pytest.fixture()
def stub_catalog(tmp_path, monkeypatch):
    cache = Cache(tmp_path / "c.sqlite3")
    catalog = Catalog(cache, StubUpstream())
    monkeypatch.setattr(appmod, "catalog", catalog)
    # /media uses the module-level _cache directly (not the catalog), so
    # point it at the tmp cache too — otherwise the stub's fake PNG bytes
    # poison the real data/cache.sqlite3 (live /media/apple served 15 B
    # of FAKEPNG until the row was deleted by hand).
    monkeypatch.setattr(appmod, "_cache", cache)
    appmod._RATE.clear()
    return catalog


def test_moe_images_lists_indexed_brand(stub_catalog):
    stub_catalog.brand("apple")  # indexes Apple
    r = client.get("/api/images", params={"page": 1, "page_size": 48})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] >= 1
    item = next(i for i in body["items"] if i["slug"] == "apple")
    assert isinstance(item["id"], int) and item["id"] > 0
    assert item["original_filename"] == "Apple Logo"
    assert item["rating"] == "safe"
    assert item["source_url"] == "https://logos-world.net/apple-logo/"


def test_moe_image_detail_real_dims(stub_catalog):
    r = client.get("/api/images/apple")
    assert r.status_code == 200
    body = r.json()
    assert body["original_filename"] == "Apple Logo"
    assert body["width"] == 770 and body["height"] == 770
    assert body["file_size"] == 7 * 1024
    assert body["png_count"] == 48 and body["svg_count"] == 12
    assert body["works"][0]["name"] == "Technology"
    # numeric id resolves to the same brand
    r2 = client.get(f"/api/images/{body['id']}")
    assert r2.status_code == 200
    assert r2.json()["slug"] == "apple"


def test_moe_image_unknown_404(stub_catalog):
    assert client.get("/api/images/no-such-brand-xyz").status_code == 404
    assert client.get("/api/images/4242424242").status_code == 404


def test_moe_rating_filter_honest(stub_catalog):
    stub_catalog.brand("apple")
    assert client.get("/api/images", params={"rating": "sensitive"}).json()["total"] == 0
    assert client.get("/api/images", params={"rating": "safe"}).json()["total"] >= 1


def test_moe_random_sort_returns_seed(stub_catalog):
    stub_catalog.brand("apple")
    body = client.get("/api/images", params={"sort": "random"}).json()
    assert body["random_seed"]


def test_moe_works_and_work_detail(stub_catalog):
    r = client.get("/api/works", params={"page_size": 100})
    assert r.status_code == 200
    assert r.json()["total"] >= 30
    tech = next(w for w in r.json()["items"] if w["id"] == "technology")
    assert tech["name"] == "Technology"
    r = client.get("/api/works/technology")
    assert r.status_code == 200
    assert r.json()["id"] == "technology"
    assert r.json()["character_count"] >= 1
    assert client.get("/api/works/nope-category").status_code == 404


def test_moe_characters_and_search_shape(stub_catalog):
    stub_catalog.brand("apple")
    r = client.get("/api/characters")
    assert r.status_code == 200
    assert any(c["slug"] == "apple" for c in r.json()["items"])
    r = client.get("/api/search", params={"q": "apple"})
    assert r.status_code == 200
    body = r.json()
    assert body["images"] and body["tags"] == []
    assert any(i["slug"] == "apple" for i in body["images"])
    assert "results" in body and "note" in body  # original keys kept


def test_moe_public_settings_and_install_auth(stub_catalog):
    r = client.get("/api/settings/public")
    assert r.status_code == 200
    assert r.json()["site_name"] == "LogosWorld"
    assert r.json()["home_slideshow_images"]
    assert client.get("/api/install/status").json() == {
        "installed": True, "restart_required": False}
    assert client.get("/api/auth/config").json() == {"mode": "password"}
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/shares/abc").status_code == 404


def test_moe_media_proxies_thumb_bytes(stub_catalog):
    stub_catalog.brand("apple")
    item = client.get("/api/images").json()["items"][0]
    r = client.get(f"/media/{item['id']}/preview/1")
    assert r.status_code == 200
    assert r.content == b"\x89PNG\r\n\x1a\nFAKEPNG"
    assert r.headers["content-type"].startswith("image/")
    assert client.get("/media/4242424242/preview/1").status_code == 404


def test_moe_view_and_favorite_return_image(stub_catalog):
    r = client.post("/api/images/apple/view")
    assert r.status_code == 200 and r.json()["slug"] == "apple"
    r = client.post("/api/images/apple/favorite")
    assert r.status_code == 200 and r.json()["slug"] == "apple"
    r = client.delete("/api/images/apple/favorite")
    assert r.status_code == 200 and r.json()["slug"] == "apple"


def test_moe_index_dims_from_thumb_filename(stub_catalog):
    stub_catalog.brand("apple")  # indexes Apple (thumb Apple-Logo-700x394.png)
    item = next(i for i in client.get("/api/images").json()["items"]
                if i["slug"] == "apple")
    assert (item["width"], item["height"]) == (700, 394)
    assert item["orientation"] == "landscape"
    land = client.get("/api/images", params={"orientation": "landscape"}).json()
    assert land["total"] >= 1
    assert all(i["orientation"] == "landscape" for i in land["items"])
    assert client.get("/api/images",
                      params={"orientation": "portrait"}).json()["total"] == 0
    res = client.get("/api/images", params={"sort": "resolution"}).json()
    areas = [i["width"] * i["height"] for i in res["items"]]
    assert areas == sorted(areas, reverse=True)


def test_index_survives_concurrent_writes(stub_catalog):
    # Regression: the shared sqlite connection used to corrupt/lose the
    # brand index under concurrent gallery/media writes (112 -> 4 rows).
    import threading
    errors = []

    def worker(t):
        try:
            for j in range(10):
                stub_catalog._index_brand_min(
                    {"slug": f"t{t}-{j}", "name": f"T{t} {j}",
                     "url": "", "thumb": ""})
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(t,)) for t in range(20)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert not errors
    assert stub_catalog.index_size() == 200
