"""Strip proxy env vars for the test process.

httpx 0.28 chokes on this VM's NO_PROXY value (bracketed IPv6 entries like
``[::1]``) while building its environment-proxy URL patterns, which breaks
``starlette.testclient.TestClient`` at import time. Unit tests never need a
proxy; live tests (test_live.py) restore the proxy env explicitly for the
server subprocess they spawn.
"""

import os

from pathlib import Path

_PROXY_VARS = (
    "http_proxy", "https_proxy", "all_proxy", "no_proxy",
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
)

SAVED_PROXY_ENV = {k: v for k, v in os.environ.items() if k in _PROXY_VARS}
for _var in _PROXY_VARS:
    os.environ.pop(_var, None)


class StubUpstream:
    """Returns evidence HTML for the exact calls Catalog makes (no network)."""

    EV = Path.home() / "workspace" / ".logosworld-rea" / "evidence"

    def __init__(self):
        self.files = {
            "brand": (self.EV / "apple_logo.html").read_text(errors="ignore"),
            "png": (self.EV / "apple_png_resp.bin").read_text(errors="ignore"),
            "svg": (self.EV / "apple_svg_resp.bin").read_text(errors="ignore"),
            "home": (self.EV / "home.html").read_text(errors="ignore"),
            "tech": (self.EV / "tech.html").read_text(errors="ignore"),
        }

    def get(self, path):
        if path == "/apple-logo/":
            return self.files["brand"]
        if path == "/":
            return self.files["home"]
        if path == "/technology/":
            return self.files["tech"]
        if path.startswith("/technology/page/"):
            return self.files["tech"]
        if path.endswith("-logo/"):
            from logosworld.upstream import UpstreamNotFound
            raise UpstreamNotFound(path)
        raise AssertionError(f"unexpected GET {path}")

    def post_form(self, path, data):
        if path == "/allpng/":
            return self.files["png"]
        if path == "/allsvg/":
            return self.files["svg"]
        raise AssertionError(f"unexpected POST {path}")

    def get_bytes(self, url):
        if url.endswith("Apple-Logo-PNG1.png"):
            return b"\x89PNG\r\n\x1a\nFAKEPNG", "image/png"
        if url.startswith("https://logos-world.net/wp-content/uploads/"):
            return b"\x89PNG\r\n\x1a\nFAKEPNG", "image/png"
        raise AssertionError(f"unexpected bytes GET {url}")
