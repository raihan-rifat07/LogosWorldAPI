"""Live smoke tests against logos-world.net — ONLY run with
LOGOSWORLD_LIVE=1. They need network + the VM egress path and are
skipped by default so unit runs never depend on upstream.
"""

import os

import pytest
import httpx  # already a runtime dependency; requests is not

pytestmark = pytest.mark.skipif(
    os.environ.get("LOGOSWORLD_LIVE") != "1",
    reason="live upstream test; set LOGOSWORLD_LIVE=1 to run")

BASE = "http://127.0.0.1:8471"


@pytest.fixture(scope="module")
def live_server():
    import subprocess, sys, time
    from conftest import SAVED_PROXY_ENV
    env = dict(os.environ)
    env.update(SAVED_PROXY_ENV)  # server needs the VM egress proxy
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "logosworld.app:app",
         "--host", "127.0.0.1", "--port", "8471"],
        cwd=str(__file__.rsplit("/tests/", 1)[0]), env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(30):
            try:
                if httpx.get(BASE + "/api/health", timeout=2).ok:
                    break
            except httpx.HTTPError:
                time.sleep(1)
        yield BASE
    finally:
        proc.terminate()


def test_live_brand_apple(live_server):
    r = httpx.get(live_server + "/api/brand/apple", timeout=90)
    assert r.status_code == 200, r.text[:300]
    b = r.json()
    assert b["name"] == "Apple"
    assert len(b["png"]["files"]) == 48
    assert len(b["svg"]["files"]) == 12


def test_live_download_png_magic_bytes(live_server):
    r = httpx.get(
        live_server + "/api/download/apple/png/Apple-Logo-PNG1.png",
        timeout=90)
    assert r.status_code == 200
    assert r.content.startswith(b"\x89PNG")
    assert "attachment" in r.headers.get("Content-Disposition", "")
    assert "X-Trademark-Notice" in r.headers


def test_live_search_finds_apple(live_server):
    r = httpx.get(live_server + "/api/search",
                      params={"q": "apple"}, timeout=90)
    assert r.status_code == 200
    assert any(x["slug"] == "apple" for x in r.json()["results"])
