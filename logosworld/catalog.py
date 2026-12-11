"""Service layer: assembles API responses from cache + upstream scraper.

No fake data: every brand/category comes from a parsed upstream page.
Search runs over the locally indexed catalogue only and says so.
"""

from __future__ import annotations

import re

from . import scraper
from .cache import DAY, Cache
from .upstream import UpstreamClient, UpstreamNotFound, UpstreamUnavailable

TRADEMARK_NOTE = (
    "All logos are trademarks of their respective owners. Logos-World.net is "
    "neither endorsed by nor affiliated with any rights holder and cannot "
    "grant any rights to use protected materials. Logos are published for "
    "informational/reference purposes only; use is at your own risk and "
    "commercial use needs the rights holder's permission."
)
SEARCH_NOTE = (
    "Search runs over the locally indexed catalogue (brands fetched from "
    "logos-world.net so far), not upstream full-text search — upstream has "
    "no search API (native WP search returns a 404 page; site search is "
    "Google Custom Search)."
)

# Fallback category names when the home page cannot be fetched. Slugs are
# NOT guessed here — entries without a discovered slug stay unverified with
# url=None until the home page resolves them.
FALLBACK_CATEGORY_NAMES = [
    "News", "TOP", "Adults", "Airlines", "Cars", "Cosmetics", "Drinks",
    "E-commerce", "Education", "Electronics", "Energy companies", "Fashion",
    "Finance / Bank", "Fitness", "Food", "Games", "Hotels", "Industrial",
    "Insurance", "Internet", "Media / TV", "Motorcycles", "Music",
    "Organizations", "Payment Systems", "Pets", "Pharma", "Retailers",
    "Restaurant", "Software", "Technology", "Watch", "YouTube", "Other",
    "Baseball", "Basketball", "Hockey", "Football", "Soccer", "Colleges",
    "NCAA", "Sports Leagues",
]


_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._~-]*$")


def valid_slug(slug) -> bool:
    """Brand/category slugs are single upstream path segments. Anything
    with slashes, query markers or dot-segments is not a slug — rejecting
    it here keeps user input out of upstream URLs (robots-disallowed
    ?az= injection, /wp-admin/ traversal, cache-key poisoning)."""
    return isinstance(slug, str) and len(slug) <= 100 \
        and ".." not in slug and bool(_SLUG_RE.match(slug.strip().lower()))


class Catalog:
    valid_slug = staticmethod(valid_slug)

    def __init__(self, cache: Cache, upstream: UpstreamClient):
        self.cache = cache
        self.upstream = upstream

    # ------------------------------------------------------------ admin lists
    def hidden_slugs(self) -> list[str]:
        return list(self.cache.get("admin:hidden") or [])

    def featured_slugs(self) -> list[str]:
        return list(self.cache.get("admin:featured") or [])

    def _visible(self, brands: list[dict]) -> list[dict]:
        hidden = set(self.hidden_slugs())
        if not hidden:
            return brands
        return [b for b in brands if b.get("slug") not in hidden]

    # ------------------------------------------------------------ home
    def home(self) -> dict:
        cached = self.cache.get("home")
        if cached is not None:
            return cached
        html_text = self.upstream.get("/")
        data = scraper.parse_home_lists(html_text)
        self.cache.set("home", data, ttl=3600)
        return data

    def categories(self) -> list[dict]:
        try:
            home = self.home()
            cats = home.get("categories") or []
        except (UpstreamUnavailable, UpstreamNotFound):
            cats = []
        if cats:
            return [
                {**c, "verified": True, "source": "home page footer"}
                for c in cats
            ]
        return [
            {"name": n, "slug": None, "url": None, "verified": False}
            for n in FALLBACK_CATEGORY_NAMES
        ]

    def top(self) -> list[dict]:
        featured = self.featured_slugs()
        if featured:
            out = []
            for slug in featured[:50]:
                try:
                    brand = self.brand(slug)
                except (UpstreamUnavailable, UpstreamNotFound):
                    continue
                out.append({"slug": brand["slug"], "name": brand["name"],
                            "url": brand["source_url"],
                            "thumb": brand.get("emblem")})
            return out
        return self._visible(self.home().get("top", []))

    def new(self) -> list[dict]:
        return self._visible(self.home().get("new", []))

    # ------------------------------------------------------------ brand
    def brand(self, slug: str) -> dict:
        if not valid_slug(slug):
            raise UpstreamNotFound(slug)
        slug = slug.strip().lower()
        key = f"brand:{slug}"
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        html_text = self.upstream.get(scraper.brand_url(slug).replace(
            scraper.BASE, ""))
        meta = scraper.parse_brand_page(html_text, slug)
        if meta is None:
            raise UpstreamNotFound(slug)
        # file lists (2 upstream POSTs, polite client throttles them)
        png_files: list[dict] = []
        svg_files: list[dict] = []
        png_html = self.upstream.post_form("/allpng/", {
            "dfold": meta["png_dfold"], "post_id": meta["post_id"] or "",
            "download_png": "1"})
        png_files = scraper.parse_file_list(png_html, slug, "png")
        if meta.get("svg_dfold"):
            svg_html = self.upstream.post_form("/allsvg/", {
                "dfold": meta["svg_dfold"], "post_id": meta["post_id"] or "",
                "download_svg": "1"})
            svg_files = scraper.parse_file_list(svg_html, slug, "svg")
        brand = {
            "slug": slug,
            "name": meta["name"],
            "category": meta["category"],
            "category_slug": meta["category_slug"],
            "updated": meta["updated"],
            "tags": meta["tags"],
            "overview": meta["overview"],
            "history": meta["history"],
            "emblem": meta["emblem"],
            "png": {"dfold": meta["png_dfold"], "files": png_files},
            "svg": {"dfold": meta["svg_dfold"], "files": svg_files},
            "related": meta["related"],
            "source_url": meta["source_url"],
            "trademark_notice": TRADEMARK_NOTE,
        }
        self.cache.set(key, brand, ttl=DAY)
        self._index_brand(brand)
        return brand

    # ------------------------------------------------------------ category
    def category(self, slug: str, page: int = 1, letter: str | None = None,
                 per_page: int = 100) -> dict:
        if not valid_slug(slug):
            raise UpstreamNotFound(slug)
        slug = slug.strip().lower()
        page = min(max(1, page), 1000)
        cache_key = f"category:{slug}:page:{page}"
        data = self.cache.get(cache_key)
        if data is None:
            path = f"/{slug}/" if page == 1 else f"/{slug}/page/{page}/"
            html_text = self.upstream.get(path)
            if scraper.is_404_page(html_text):
                raise UpstreamNotFound(slug)
            data = scraper.parse_category_page(html_text, slug)
            self.cache.set(cache_key, data, ttl=DAY)
            for b in data["brands"]:
                self._index_brand_min(b)
        brands = self._visible(list(data["brands"]))
        if letter:
            letter = letter.strip().lower()
            if len(letter) == 1:
                brands = [b for b in brands
                          if b["name"].lower().startswith(letter)]
        total = len(brands)
        # `brands` is already exactly one upstream page (~60 entries);
        # slicing it by (page-1)*per_page dropped most of every page > 1.
        # letter filter applies across the fetched page only (upstream ?az=
        # is robots-disallowed, so we never fetch it); be honest about that.
        page_brands = brands[:per_page]
        return {
            "category": slug,
            "page": page,
            "pages": data["pages"],
            "total": total,
            "per_page": per_page,
            "brands": page_brands,
            "letter": letter,
            "letter_note": ("Letter filter applies to the fetched category "
                            "page only; upstream ?az= is robots-disallowed.")
            if letter else None,
        }

    # ------------------------------------------------------------ search index
    def _index_brand_min(self, b: dict) -> None:
        def _add(idx: dict) -> dict:
            idx[b["slug"]] = {"slug": b["slug"], "name": b["name"],
                              "url": b.get("url"), "thumb": b.get("thumb")}
            return idx
        self.cache.update_json("index", {}, _add, ttl=7 * DAY)

    def _index_brand(self, brand: dict) -> None:
        self._index_brand_min({
            "slug": brand["slug"], "name": brand["name"],
            "url": brand["source_url"], "thumb": brand.get("emblem")})

    def index_size(self) -> int:
        return len(self.cache.get("index") or {})

    def search(self, q: str, category: str | None = None,
               page: int = 1, per_page: int = 24,
               warm_fetches: int = 3) -> dict:
        """Substring search over the local index. Warms the index from home
        lists (and the requested category page 1) when cold — at most
        ``warm_fetches`` upstream calls per search."""
        q = (q or "").strip().lower()
        page = max(1, page)
        per_page = min(max(1, per_page), 1000)
        fetches = 0
        idx = self.cache.get("index") or {}
        if not idx and fetches < warm_fetches:
            try:
                home = self.home()
                fetches += 1
                for b in home.get("top", []) + home.get("new", []):
                    self._index_brand_min(b)
                idx = self.cache.get("index") or {}
            except (UpstreamUnavailable, UpstreamNotFound):
                pass
        if category and fetches < warm_fetches:
            try:
                self.category(category, page=1)
                fetches += 1
                idx = self.cache.get("index") or {}
            except (UpstreamUnavailable, UpstreamNotFound):
                pass
        results = [b for b in idx.values()
                   if not q or q in b["name"].lower()]
        results = self._visible(results)
        if category:
            # keep only brands in the category — index entries carry no
            # category, so intersect with the (cached) category page 1.
            try:
                cat = self.category(category, page=1)
                allowed = {b["slug"] for b in cat["brands"]}
                results = [b for b in results if b["slug"] in allowed]
            except (UpstreamUnavailable, UpstreamNotFound):
                results = []
        results.sort(key=lambda b: b["name"].lower())
        total = len(results)
        start = (page - 1) * per_page
        return {
            "q": q or None,
            "category": category,
            "page": page,
            "per_page": per_page,
            "total": total,
            "indexed_brands": len(idx),
            "results": results[start:start + per_page],
            "note": SEARCH_NOTE,
        }

    # ------------------------------------------------------------ media proxy
    def download_media(self, url: str) -> tuple[bytes, str]:
        """Fetch an upstream image (emblem/thumb) for the /media proxy.
        No format validation — thumbs may be webp/jpg/png."""
        return self.upstream.get_bytes(url)

    # ------------------------------------------------------------ download
    def download(self, slug: str, kind: str, filename: str) -> tuple[bytes, str]:
        """Resolve a file through the cached brand record and proxy the
        direct upstream file URL. Never serves a guessed path."""
        if kind not in ("png", "svg"):
            raise UpstreamNotFound(filename)
        brand = self.brand(slug)
        files = brand["png"]["files"] if kind == "png" else brand["svg"]["files"]
        match = next((f for f in files if f["file"] == filename), None)
        if match is None:
            raise UpstreamNotFound(filename)
        key = f"file:{slug}:{kind}:{filename}"
        cached = self.cache.get_file(key)
        if cached is not None:
            return cached
        image_dir = "imageup" if kind == "png" else "SVGimage"
        dfold = brand["png"]["dfold"] if kind == "png" else brand["svg"]["dfold"]
        url = scraper.file_preview_url(image_dir, dfold, filename)
        # For SVG the listing preview is a .jpg render; the real file is the
        # .svg at the same path — preview_url would be wrong, so build from
        # image_dir/dfold/filename (verified pattern, REAPACK §5).
        content, ctype = self.upstream.get_bytes(url)
        if kind == "png" and not content.startswith(b"\x89PNG"):
            raise UpstreamUnavailable("upstream returned non-PNG bytes")
        if kind == "svg" and not content.lstrip().startswith(b"<svg") \
                and b"<svg" not in content[:4096]:
            raise UpstreamUnavailable("upstream returned non-SVG bytes")
        self.cache.set_file(key, content, ctype, ttl=7 * DAY)
        return content, ctype
