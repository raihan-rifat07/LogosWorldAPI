"""MoeGallery-compatible shim over the logo catalogue.

The copied MoeGallery Vue frontend talks to Moe's own API
(GET /api/images, /api/works, /api/characters, /api/search, ...).
This module adapts our real logo data (Catalog) to the shapes that
frontend expects — no fake brands, no invented rows. Every item comes
from the locally indexed catalogue or a real upstream brand page.

Identity: Moe uses numeric ids. A brand's id is a stable hash of its
slug, so the same brand always gets the same id and the mapping can be
reversed by scanning the index (plus a small persisted id->slug map).
"""

from __future__ import annotations

import hashlib
import random
import re
from datetime import datetime

from .upstream import UpstreamNotFound

_IDMAP_KEY = "moe:idmap"
_IDMAP_TTL = 7 * 86400


def brand_id(slug: str) -> int:
    digest = hashlib.sha256(slug.encode("utf-8")).hexdigest()
    return (int(digest[:8], 16) % 2_147_483_646) + 1


def _parse_updated(value: str | None) -> str | None:
    """'Oct 26, 2026' -> ISO string. None when unparseable (never guessed)."""
    if not value:
        return None
    for fmt in ("%b %d, %Y", "%B %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value.strip(), fmt).isoformat()
        except ValueError:
            continue
    return None


def _remember_idmap(catalog, slug: str) -> None:
    try:
        catalog.cache.update_json(
            _IDMAP_KEY, {},
            lambda m: {**m, str(brand_id(slug)): slug},
            ttl=_IDMAP_TTL)
    except Exception:
        pass


def resolve_slug(catalog, ident) -> str:
    """Numeric id or slug string -> brand slug. Raises UpstreamNotFound."""
    text = str(ident).strip()
    if text.isdigit():
        if len(text) > 18:
            raise UpstreamNotFound(ident)
        wanted = int(text)
        mapping = catalog.cache.get(_IDMAP_KEY) or {}
        if str(wanted) in mapping:
            return mapping[str(wanted)]
        idx = catalog.cache.get("index") or {}
        for slug in idx:
            if brand_id(slug) == wanted:
                return slug
        raise UpstreamNotFound(ident)
    return text.lower()


def _orientation_of(entry: dict) -> str:
    dims = _dims_from_url(entry.get("thumb") or "")
    if not dims:
        return "square"
    w, h = dims
    return "landscape" if w > h else "portrait" if h > w else "square"


def _area_of(entry: dict) -> int:
    dims = _dims_from_url(entry.get("thumb") or "")
    return dims[0] * dims[1] if dims else 512 * 512


def _dims_from_url(url: str) -> tuple[int, int] | None:
    """Real dimensions from a WordPress thumb filename, e.g.
    `Visa-Logo-500x281.webp` -> (500, 281). The file really is that size,
    so the masonry can lay the row out with the true aspect ratio.
    Returns None when the filename carries no dimensions."""
    m = re.search(r"(\d{2,5})x(\d{2,5})\.(?:png|jpe?g|webp|svg)(?:[?#]|$)",
                  url or "", re.IGNORECASE)
    if not m:
        return None
    w, h = int(m.group(1)), int(m.group(2))
    return (w, h) if w > 0 and h > 0 else None


def image_from_index(catalog, entry: dict) -> dict:
    """Image-like object from a lightweight index entry (no brand fetch)."""
    slug = entry["slug"]
    name = entry["name"]
    thumb = entry.get("thumb") or ""
    _remember_idmap(catalog, slug)
    dims = _dims_from_url(thumb)
    width, height = dims if dims else (512, 512)
    return {
        "id": brand_id(slug),
        "slug": slug,
        "media_version": 1,
        "original_filename": f"{name} Logo",
        "filename": f"{name} Logo",
        "width": width,
        "height": height,
        "orientation": ("landscape" if width > height else
                        "portrait" if height > width else "square"),
        "file_size": 0,
        "rating": "safe",
        "dynamic_range": "sdr",
        "bit_depth": 0,
        "color_profile": "",
        "mime_type": "image/png",
        "is_animated": False,
        "artist_name": "",
        "source_url": entry.get("url") or f"https://logos-world.net/{slug}-logo/",
        "created_at": None,
        "view_count": 0,
        "favorite_count": 0,
        "works": [],
        "characters": [],
        "preview_url": thumb,
        "thumbnail_url": thumb,
        "original_url": thumb,
    }


def image_from_brand(catalog, brand: dict) -> dict:
    """Full image-like object from a fetched brand record (real dims)."""
    slug = brand["slug"]
    name = brand["name"]
    _remember_idmap(catalog, slug)
    png_files = (brand.get("png") or {}).get("files") or []
    svg_files = (brand.get("svg") or {}).get("files") or []
    first = png_files[0] if png_files else None
    width = int(first.get("width") or 512) if first else 512
    height = int(first.get("height") or 512) if first else 512
    size_kb = float(first.get("size_kb") or 0) if first else 0
    orientation = "landscape" if width > height else "portrait" if height > width else "square"
    preview = (first or {}).get("preview_url") or brand.get("emblem") or ""
    return {
        "id": brand_id(slug),
        "slug": slug,
        "media_version": 1,
        "original_filename": f"{name} Logo",
        "filename": f"{name} Logo",
        "width": width,
        "height": height,
        "orientation": orientation,
        "file_size": int(size_kb * 1024),
        "rating": "safe",
        "dynamic_range": "sdr",
        "bit_depth": 0,
        "color_profile": "",
        "mime_type": "image/png",
        "is_animated": False,
        "artist_name": "",
        "source_url": brand.get("source_url") or f"https://logos-world.net/{slug}-logo/",
        "created_at": _parse_updated(brand.get("updated")),
        "view_count": 0,
        "favorite_count": 0,
        "works": ([{"id": brand.get("category_slug") or "",
                    "name": brand.get("category") or ""}]
                  if brand.get("category") else []),
        "characters": [{"id": brand_id(t.strip().lower()), "name": t.strip()}
                       for t in (brand.get("tags") or []) if t.strip()],
        "preview_url": preview,
        "thumbnail_url": preview,
        "original_url": preview,
        "png_count": len(png_files),
        "svg_count": len(svg_files),
        "png_files": png_files,
        "svg_files": svg_files,
        "category": brand.get("category") or "",
        "category_slug": brand.get("category_slug") or "",
    }


def character_from_index(catalog, entry: dict) -> dict:
    img = image_from_index(catalog, entry)
    return {
        "id": img["id"],
        "slug": entry["slug"],
        "name": entry["name"],
        "original_name": entry["name"],
        "description": "",
        "avatar_image": img,
        "work": {"id": "", "name": ""},
        "image_count": 0,
    }


def character_from_brand(catalog, brand: dict) -> dict:
    img = image_from_brand(catalog, brand)
    png_n = len((brand.get("png") or {}).get("files") or [])
    svg_n = len((brand.get("svg") or {}).get("files") or [])
    return {
        "id": img["id"],
        "slug": brand["slug"],
        "name": brand["name"],
        "original_name": brand["name"],
        "description": (brand.get("overview") or "")[:300],
        "avatar_image": img,
        "work": {"id": brand.get("category_slug") or "",
                 "name": brand.get("category") or ""},
        "image_count": png_n + svg_n,
    }


def work_from_category(catalog, cat: dict, cover=None) -> dict:
    return {
        "id": cat.get("slug") or "",
        "name": cat.get("name") or "",
        "original_name": cat.get("name") or "",
        "cover_image": cover,
        "character_count": 0,
        "image_count": 0,
        "tagline": "",
        "production_year": None,
        "run_time_minutes": None,
        "community_rating": None,
        "content_rating": "",
        "status": "",
        "genres": "",
        "studios": "",
        "description": "",
        "official_site": "",
        "created_at": None,
    }


# ------------------------------------------------------------ list endpoints
def _category_all(catalog, slug: str, cap: int = 12) -> list[dict]:
    """All brands of a category (warms every upstream page once, cached
    24h afterwards). Returns the de-duplicated brand list."""
    first = catalog.category(slug, page=1)
    brands = list(first["brands"])
    pages = int(first.get("pages") or 1)
    seen = {b["slug"] for b in brands}
    for page in range(2, min(pages, cap) + 1):
        data = catalog.category(slug, page=page)
        for b in data["brands"]:
            if b["slug"] not in seen:
                seen.add(b["slug"])
                brands.append(b)
    return brands


def _all_indexed(catalog, q: str = "") -> list[dict]:
    """All indexed brands (warming the index from home lists if cold)."""
    catalog.search(q, per_page=1)  # warm-up only; list read below
    idx = catalog.cache.get("index") or {}
    # search() returns paginated results; for the full list read the index.
    items = list(idx.values())
    hidden = set(catalog.hidden_slugs())
    if hidden:
        items = [b for b in items if b["slug"] not in hidden]
    if q:
        q = q.lower()
        items = [b for b in items if q in b["name"].lower()]
    return items


def list_images(catalog, page: int = 1, page_size: int = 48, sort: str = "latest",
                work_id: str | None = None, character_id=None,
                rating: str | None = None, orientation: str | None = None,
                q: str | None = None, random_seed=None) -> dict:
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    if rating and rating != "safe":
        return {"items": [], "total": 0}
    seed = None
    if character_id not in (None, ""):
        slug = resolve_slug(catalog, character_id)
        brand = catalog.brand(slug)
        items = [image_from_brand(catalog, brand)]
        total = 1
        if orientation and items[0]["orientation"] != orientation:
            return {"items": [], "total": 0}
    elif work_id:
        brands = _category_all(catalog, str(work_id))
        if orientation:
            brands = [b for b in brands if _orientation_of(b) == orientation]
        total = len(brands)
        start = (page - 1) * page_size
        brands = brands[start:start + page_size]
        items = [image_from_index(catalog, b) for b in brands]
        return {"items": items, "total": total}
    else:
        entries = _all_indexed(catalog, q or "")
        if orientation:
            entries = [b for b in entries if _orientation_of(b) == orientation]
        if sort == "random":
            seed = int(random_seed) if str(random_seed or "").isdigit() else random.randint(1, 2_147_483_646)
            rng = random.Random(seed)
            rng.shuffle(entries)
        elif sort == "resolution":
            entries.sort(key=_area_of, reverse=True)
        elif sort == "favorites":
            # No favourite counts exist for logos; same order as latest.
            entries.reverse()
        else:  # latest: most recently indexed first
            entries.reverse()
        total = len(entries)
        start = (page - 1) * page_size
        entries = entries[start:start + page_size]
        items = [image_from_index(catalog, b) for b in entries]
    out = {"items": items, "total": total}
    if sort == "random":
        out["random_seed"] = seed
    return out


def get_image(catalog, ident) -> dict:
    slug = resolve_slug(catalog, ident)
    return image_from_brand(catalog, catalog.brand(slug))


def list_works(catalog, q: str = "", page: int = 1, page_size: int = 48) -> dict:
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    cats = [c for c in catalog.categories() if c.get("slug")]
    if q:
        q = q.strip().lower()
        cats = [c for c in cats if q in c["name"].lower()]
    total = len(cats)
    start = (page - 1) * page_size
    return {"items": [work_from_category(catalog, c)
                      for c in cats[start:start + page_size]],
            "total": total}


def get_work(catalog, slug: str) -> dict:
    slug = str(slug).strip().lower()
    cats = {c["slug"]: c for c in catalog.categories() if c.get("slug")}
    if slug not in cats:
        raise UpstreamNotFound(slug)
    data = catalog.category(slug, page=1, per_page=1)
    cover = image_from_index(catalog, data["brands"][0]) if data["brands"] else None
    work = work_from_category(catalog, cats[slug], cover=cover)
    work["character_count"] = len(_category_all(catalog, slug))
    work["image_count"] = work["character_count"]
    return work


def list_characters(catalog, q: str = "", work_id: str | None = None,
                    page: int = 1, page_size: int = 48) -> dict:
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    if work_id:
        brands = _category_all(catalog, str(work_id))
        total = len(brands)
        start = (page - 1) * page_size
        brands = brands[start:start + page_size]
        items = [character_from_index(catalog, b) for b in brands]
        return {"items": items, "total": total}
    entries = _all_indexed(catalog, q or "")
    entries.sort(key=lambda b: b["name"].lower())
    total = len(entries)
    start = (page - 1) * page_size
    entries = entries[start:start + page_size]
    return {"items": [character_from_index(catalog, b) for b in entries],
            "total": total}


def get_character(catalog, ident) -> dict:
    slug = resolve_slug(catalog, ident)
    return character_from_brand(catalog, catalog.brand(slug))


def search_moe(catalog, q: str, base=None) -> dict:
    base = base if base is not None else catalog.search(q, per_page=48)
    results = base["results"]
    images = [image_from_index(catalog, b) for b in results]
    cats = [c for c in catalog.categories()
            if c.get("slug") and q.strip().lower() in c["name"].lower()]
    return {
        **base,
        "images": images,
        "works": [work_from_category(catalog, c) for c in cats],
        "characters": [character_from_index(catalog, b) for b in results],
        "tags": [],
    }


def public_settings(catalog) -> dict:
    top = catalog.top()
    slides = [image_from_index(catalog, b) for b in top[:12]]
    return {
        "site_name": "LogosWorld",
        "home_slideshow_images": slides,
        "home_hero_image": slides[0] if slides else None,
        "works_hero_image": None,
        "characters_hero_image": None,
        "ratings_hero_image": None,
    }


def media_target(catalog, ident, variant: str) -> str | None:
    """Upstream emblem/preview URL for /media/{id}/{variant}/{version}."""
    try:
        slug = resolve_slug(catalog, ident)
    except UpstreamNotFound:
        return None
    idx = catalog.cache.get("index") or {}
    entry = idx.get(slug)
    if entry and entry.get("thumb"):
        return entry["thumb"]
    # Not indexed yet (e.g. direct /images/:id link): fetch the brand once;
    # the brand call indexes it, so the next request is cheap.
    try:
        brand = catalog.brand(slug)
    except UpstreamNotFound:
        return None
    # UpstreamUnavailable propagates as 502 instead of a misleading 404.
    return brand.get("emblem") or None
