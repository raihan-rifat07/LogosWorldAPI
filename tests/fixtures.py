"""Synthetic upstream HTML fixtures, generated in-repo.

These mimic the exact markup shapes the parsers target (verified against
real logos-world.net pages during development) so the test suite runs on
a fresh clone — it previously read saved evidence HTML from a path
outside the repo (~/workspace/.logosworld-rea/evidence/), which made
33 of 41 tests error anywhere else.
"""

BASE = "https://logos-world.net"


def _card(cls, slug, name, meta=None):
    meta_html = f'<div class="lw-new-logo-meta">{meta}</div>' if meta else ""
    return (
        f'<article class="{cls}"><a href="{BASE}/{slug}-logo/">'
        f'<img src="{BASE}/wp-content/uploads/{name}-Logo-500x281.webp" '
        f'alt="{name} Logo">'
        f'<div class="lw-{cls.split("-")[1]}-logo-title">{name} Logo</div>'
        f"{meta_html}</a></article>"
    )


def home_html() -> str:
    top = [("visa", "Visa"), ("youtube", "YouTube"), ("nike", "Nike")] + [
        (f"top-brand-{i}", f"Top Brand {i}") for i in range(9)
    ]
    new = [("troy-trojans", "Troy Trojans")] + [
        (f"new-brand-{i}", f"New Brand {i}") for i in range(11)
    ]
    categories = [
        ("Technology", "technology"), ("Software", "programs"),
        ("Electronics", "electronics-logos"), ("Hotels", "hotel"),
        ("YouTube", "youtube-logos"), ("Adults", "adult"),
    ] + [(f"Category {i}", f"category-{i}") for i in range(35)]
    parts = [_card("lw-top-logo-card", s, n) for s, n in top]
    parts += [
        _card("lw-new-logo-card", s, n,
              meta="December 2026" if i == 0 else "November 2026")
        for i, (s, n) in enumerate(new)
    ]
    parts += [
        f'<a href="{BASE}/{slug}/">{name}</a>' for name, slug in categories
    ]
    return "<html><body>" + "\n".join(parts) + "</body></html>"


def tech_html() -> str:
    brands = [("abb", "ABB"), ("apple", "Apple"), ("amd", "AMD")] + [
        (f"tech-brand-{i}", f"Tech Brand {i}") for i in range(57)
    ]
    parts = [
        f'<a href="{BASE}/{slug}-logo/">{name} Logo</a>' for slug, name in brands
    ]
    parts.append(
        f'<img src="{BASE}/wp-content/uploads/Apple-Logo-120x67.png" '
        'alt="Apple Logo">'
    )
    parts += [
        f'<a href="{BASE}/technology/page/{n}/">{n}</a>' for n in range(2, 7)
    ]
    return "<html><body>" + "\n".join(parts) + "</body></html>"


def apple_html() -> str:
    return f"""<html><head><title>Apple Logo, symbol, meaning, history, PNG, brand</title></head>
<body>
<nav aria-label="Breadcrumbs"><a href="{BASE}/"><span>Home</span></a>
<a href="{BASE}/technology/"><span>Technology Logos</span></a></nav>
<img src="{BASE}/wp-content/uploads/Apple-Logo-700x394.png" alt="Apple Logo">
<div>Update: Oct 26, 2026</div>
<div>Brand overview</div><p>Steve Jobs, Steve Wozniak and Ronald Wayne founded Apple.</p>
<h3>1976 – 1977</h3><p>First era.</p>
<h3>1977 – 1998</h3><p>Second era.</p>
<h3>1998 – today</h3><p>Third era.</p>
<form action="/allpng/" method="post">
<input type="hidden" name="dfold" value="Apple">
<input type="hidden" name="post_id" value="944">
</form>
<form action="/allsvg/" method="post">
<input type="hidden" name="dfold" value="Apple_281123">
<input type="hidden" name="post_id" value="944">
</form>
</body></html>"""


def _file_item(filename, image_dir, dfold, preview, size, resolution=None):
    res = f"<span class='img-res'>{resolution}</span>" if resolution else ""
    return (
        '<div class="img-item">'
        f'<input type="hidden" name="image_file" value="{filename}">'
        f'<input type="hidden" name="image_dir" value="{image_dir}">'
        f'<input type="hidden" name="dfold" value="{dfold}">'
        f"<div style=\"background-image: url('{preview}')\"></div>"
        f"<span class='img-size'>{size}</span>{res}</div>"
    )


def png_list_html() -> str:
    items = [
        _file_item(
            "Apple-Logo-PNG1.png", "imageup", "Apple",
            f"{BASE}/imageup/Apple/Apple-Logo-PNG1.png",
            "7 kb", resolution="770х770",  # Cyrillic х, as upstream sends
        )
    ]
    items += [
        _file_item(
            f"Apple-Logo-PNG{i}.png", "imageup", "Apple",
            f"{BASE}/imageup/Apple/Apple-Logo-PNG{i}.png",
            "10 kb", resolution="500x500",
        )
        for i in range(2, 49)
    ]
    return "<html><body>" + "\n".join(items) + "</body></html>"


def svg_list_html() -> str:
    items = [
        _file_item(
            f"Apple_({i}).svg", "SVGimage", "Apple_281123",
            f"{BASE}/SVGimage/Apple_281123/Apple_({i}).jpg",
            "5.31 kb" if i == 1 else "6 kb",
        )
        for i in range(1, 13)
    ]
    return "<html><body>" + "\n".join(items) + "</body></html>"


def not_found_html() -> str:
    return ("<html><head><title>Page not found – Logos World</title></head>"
            "<body>Nothing here.</body></html>")


FIXTURES = {
    "home.html": home_html,
    "tech.html": tech_html,
    "apple_logo.html": apple_html,
    "apple_png_resp.bin": png_list_html,
    "apple_svg_resp.bin": svg_list_html,
    "_s_apple.html": not_found_html,
}
