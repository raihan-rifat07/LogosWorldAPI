"""Pure HTML parsers for logos-world.net — stdlib only, no network.

Every parser works on saved evidence HTML and is covered by tests in
``tests/``. Nothing here guesses values: dfold/post_id/file names all come
from the page itself. See ``~/workspace/.logosworld-rea/REAPACK.md``.
"""

from __future__ import annotations

import html as _html
import re
from urllib.parse import quote, unquote, urljoin

BASE = "https://logos-world.net"
# Cyrillic small letter KHA (U+0445) used by upstream in resolutions like "770х770".
_CYR_X = "\u0445"


def clean_text(s: str) -> str:
    """Unescape entities, collapse whitespace."""
    return re.sub(r"\s+", " ", _html.unescape(s or "")).strip()


def normalise_resolution(raw: str) -> str:
    """'770х770' (Cyrillic х) -> '770x770'."""
    return clean_text(raw).replace(_CYR_X, "x").replace("×", "x").replace("X", "x")


def parse_resolution(raw: str) -> tuple[int | None, int | None]:
    """'770x770' -> (770, 770); garbage -> (None, None)."""
    m = re.match(r"^(\d+)\s*x\s*(\d+)$", normalise_resolution(raw))
    if not m:
        return None, None
    return int(m.group(1)), int(m.group(2))


def parse_size_kb(raw: str) -> float | None:
    """'7 kb' / '107.77 kb' / '1.2 mb' -> size in KB."""
    m = re.search(r"([\d.,]+)\s*(kb|mb)", clean_text(raw), re.I)
    if not m:
        return None
    val = float(m.group(1).replace(",", "."))
    return round(val * 1024, 2) if m.group(2).lower() == "mb" else val


def brand_slug_from_url(url: str) -> str | None:
    """'https://logos-world.net/apple-logo/' -> 'apple'."""
    m = re.match(r"^https?://logos-world\.net/([A-Za-z0-9._\-~%]+)-logo/?$", url.strip())
    if not m:
        return None
    return unquote(m.group(1)).lower()


def brand_url(slug: str) -> str:
    return f"{BASE}/{quote(slug, safe='')}-logo/"


def file_preview_url(image_dir: str, dfold: str, filename: str) -> str:
    return (f"{BASE}/{image_dir}/{quote(dfold, safe='')}/"
            f"{quote(filename, safe='()')}")


def download_api_url(slug: str, kind: str, filename: str) -> str:
    return (f"/api/download/{quote(slug, safe='')}/{kind}/"
            f"{quote(filename, safe='()')}")


# ---------------------------------------------------------------- home page

def parse_home_lists(html_text: str) -> dict:
    """Return {'top': [...], 'new': [...], 'categories': [...]}.

    Each brand entry: {slug, name, url, thumb, meta?}.
    Categories: {name, slug, url} discovered from the footer links.
    """
    out: dict = {"top": [], "new": [], "categories": []}
    for key, card_class in (("top", "lw-top-logo-card"),
                            ("new", "lw-new-logo-card")):
        # Segment matchers must not cross </article>: the optional meta
        # group otherwise stretches into a later card and swallows every
        # card in between (top list collapsed to 1 when cards had no meta).
        seg = r'(?:(?!</article>).)*?'
        cards = re.findall(
            r'<article class="' + card_class + r'">\s*<a href="([^"]+)"[^>]*>'
            + seg + r'<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"[^>]*>'
            + seg + r'<div class="lw-(?:top|new)-logo-title">([^<]+)</div>'
            r'(?:' + seg + r'<div class="lw-new-logo-meta">([^<]*)</div>)?',
            html_text, re.S,
        )
        seen = set()
        for url, thumb, _alt, title, meta in cards:
            slug = brand_slug_from_url(url)
            if not slug or slug in seen:
                continue
            seen.add(slug)
            entry = {
                "slug": slug,
                "name": clean_text(title).removesuffix(" Logo"),
                "url": url,
                "thumb": thumb,
            }
            if meta:
                entry["meta"] = clean_text(meta)
            out[key].append(entry)
    # categories: single-segment internal footer links
    seen_slugs: set[str] = set()
    for url, slug, name in re.findall(
        r'<a[^>]+href="(https://logos-world\.net/([a-z0-9\-]+)/)"[^>]*>([^<]{2,40})</a>',
        html_text,
    ):
        name = clean_text(name)
        if slug in seen_slugs or name.lower() in ("home", "contact us"):
            continue
        seen_slugs.add(slug)
        out["categories"].append({"name": name, "slug": slug, "url": url})
    return out


# ---------------------------------------------------------------- category page

def parse_category_page(html_text: str, category_slug: str) -> dict:
    """Return {'brands': [...], 'pages': int, 'total': int|None}.

    Brands: {slug, name, url, thumb?}. Pagination: highest /page/N/ link.
    """
    brands: list[dict] = []
    seen: set[str] = set()
    # brand links: <a href=".../slug-logo/" ...>Name Logo</a>
    for url, title in re.findall(
        r'<a href="(https://logos-world\.net/[^"]+-logo/)"[^>]*>([^<]+)</a>',
        html_text,
    ):
        slug = brand_slug_from_url(url)
        if not slug or slug in seen:
            continue
        seen.add(slug)
        brands.append({
            "slug": slug,
            "name": clean_text(title).removesuffix(" Logo"),
            "url": url,
        })
    # thumbs: 120x67 images keyed by brand slug in the URL filename
    thumbs: dict[str, str] = {}
    for src, alt in re.findall(r'<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"', html_text):
        m = re.search(r"/([^/]+)-Logo-120x67\.", src)
        if m:
            thumbs[m.group(1).lower()] = src
    for b in brands:
        key = b["slug"].lower()
        if key in thumbs:
            b["thumb"] = thumbs[key]
    pages = 1
    for n in re.findall(rf"/{re.escape(category_slug)}/page/(\d+)/", html_text):
        pages = max(pages, int(n))
    return {"brands": brands, "pages": pages, "total": None}


# ---------------------------------------------------------------- brand page

def parse_brand_page(html_text: str, slug: str) -> dict | None:
    """Parse a brand page. Returns None when the page is a 404 template."""
    if re.search(r"<title>\s*Page not found", html_text):
        return None
    title_m = re.search(r"<title>(.*?)</title>", html_text, re.S)
    title = clean_text(title_m.group(1)) if title_m else ""
    name = title.split(" Logo,")[0].split(" Logo |")[0] if title else slug
    # download forms: /allpng/ and /allsvg/
    forms: dict[str, dict] = {}
    for action, body in re.findall(
        r'<form action="(/all(?:png|svg)/)"[^>]*>(.*?)</form>', html_text, re.S
    ):
        inputs = dict(re.findall(
            r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"', body))
        forms[action.strip("/")] = inputs
    if "allpng" not in forms:
        return None  # not a brand page (no download forms)
    png_dfold = forms["allpng"].get("dfold", "")
    svg_dfold = forms.get("allsvg", {}).get("dfold", "")
    post_id = forms["allpng"].get("post_id") or forms.get("allsvg", {}).get("post_id")
    # update date
    upd = re.search(r"Update:\s*([A-Za-z]+\s+\d{1,2},\s+\d{4})", html_text)
    updated = upd.group(1) if upd else None
    # category: breadcrumb trail — <nav aria-label="Breadcrumbs">, last
    # trail item is "{Category} Logos" -> /{category-slug}/
    category = None
    category_slug = None
    bc = re.search(
        r'<nav aria-label="Breadcrumbs".*?</nav>', html_text, re.S)
    if bc:
        crumbs = re.findall(
            r'<a href="(https://logos-world\.net/[a-z0-9\-]+/)"[^>]*>'
            r"<span[^>]*>([^<]+)</span></a>", bc.group(0))
        for href, text in crumbs:
            t = clean_text(text)
            if t.lower() == "home":
                continue
            category = t.removesuffix(" Logos")
            category_slug = href.rstrip("/").rsplit("/", 1)[-1]
    # emblem: first img whose alt is exactly "{Name} Logo"
    emblem = None
    for src, alt in re.findall(r'<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"', html_text):
        if clean_text(alt).lower() == f"{name.lower()} logo":
            emblem = src
            break
    # overview: first paragraph(s) after "Brand overview"
    overview = ""
    m = re.search(r"Brand overview</div>.*?<p>(.*?)</p>", html_text, re.S)
    if m:
        overview = clean_text(re.sub(r"<[^>]+>", " ", m.group(1)))
    # history: h3 era headings + the text paragraphs that follow them
    # (skipping image-only paragraphs) until the next heading
    history: list[dict] = []
    for era_m in re.finditer(r"<h3[^>]*>(.*?)</h3>", html_text, re.S):
        body = html_text[era_m.end():]
        nxt = re.search(r"<h[23][^>]*>", body)
        if nxt:
            body = body[:nxt.start()]
        paras = [clean_text(re.sub(r"<[^>]+>", " ", p))
                 for p in re.findall(r"<p>(.*?)</p>", body, re.S)]
        text = " ".join(p for p in paras if p)
        history.append({"era": clean_text(era_m.group(1)), "text": text})
    # related logos: links in the "OTHER LOGOS" area — best effort: any
    # -logo/ link on the page that is not this brand
    related: list[dict] = []
    seen_rel: set[str] = set()
    for url, title in re.findall(
        r'<a href="(https://logos-world\.net/[^"]+-logo/)"[^>]*>([^<]+)</a>',
        html_text,
    ):
        s = brand_slug_from_url(url)
        if not s or s == slug or s in seen_rel:
            continue
        seen_rel.add(s)
        related.append({"slug": s, "name": clean_text(title).removesuffix(" Logo")})
    return {
        "slug": slug,
        "name": name,
        "category": category,
        "category_slug": category_slug,
        "updated": updated,
        "tags": [],
        "overview": overview,
        "history": history,
        "emblem": emblem,
        "png_dfold": png_dfold,
        "svg_dfold": svg_dfold or None,
        "post_id": post_id,
        "related": related[:12],
        "source_url": brand_url(slug),
    }


# ---------------------------------------------------------------- file lists

def parse_file_list(html_text: str, slug: str, kind: str) -> list[dict]:
    """Parse a POST /allpng/ or /allsvg/ response into file entries.

    kind: 'png' | 'svg'. Each entry: file, resolution/width/height (PNG),
    size_kb, preview_url (verbatim from the page), download_url (our API).
    """
    items = html_text.split('class="img-item"')[1:]
    out: list[dict] = []
    for chunk in items:
        chunk = chunk[:2000]
        file_m = re.search(r'name="image_file" value="([^"]+)"', chunk)
        dir_m = re.search(r'name="image_dir" value="([^"]+)"', chunk)
        dfold_m = re.search(r'name="dfold" value="([^"]+)"', chunk)
        if not file_m or not dir_m or not dfold_m:
            continue
        filename = _html.unescape(file_m.group(1))
        image_dir = dir_m.group(1)
        dfold = dfold_m.group(1)
        preview_m = re.search(r"background-image:\s*url\('([^']+)'\)", chunk)
        preview = preview_m.group(1) if preview_m else file_preview_url(
            image_dir, dfold, filename)
        entry: dict = {
            "file": filename,
            "size_kb": parse_size_kb(
                re.search(r"class='img-size'>([^<]*)<", chunk).group(1)
                if re.search(r"class='img-size'>([^<]*)<", chunk) else ""),
            "preview_url": preview,
            "download_url": download_api_url(slug, kind, filename),
        }
        res_m = re.search(r"class='img-res'>([^<]*)<", chunk)
        if res_m:
            w, h = parse_resolution(res_m.group(1))
            entry["resolution"] = normalise_resolution(res_m.group(1))
            entry["width"] = w
            entry["height"] = h
        out.append(entry)
    return out


def is_404_page(html_text: str) -> bool:
    return bool(re.search(r"<title>\s*Page not found", html_text))
