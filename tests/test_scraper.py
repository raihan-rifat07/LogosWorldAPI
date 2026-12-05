"""Parser tests against saved upstream evidence HTML (fixtures only,
no live network). Evidence: ~/workspace/.logosworld-rea/evidence/"""

from pathlib import Path

import pytest

from logosworld import scraper

EVIDENCE = Path.home() / "workspace" / ".logosworld-rea" / "evidence"


def read(name):
    return (EVIDENCE / name).read_text(encoding="utf-8", errors="ignore")


@pytest.fixture(scope="module")
def home():
    return read("home.html")


@pytest.fixture(scope="module")
def apple():
    return read("apple_logo.html")


@pytest.fixture(scope="module")
def tech():
    return read("tech.html")


@pytest.fixture(scope="module")
def allpng():
    return read("apple_png_resp.bin")


@pytest.fixture(scope="module")
def allsvg():
    return read("apple_svg_resp.bin")


# ------------------------------------------------------------ home
def test_home_top_logos(home):
    top = scraper.parse_home_lists(home)["top"]
    assert len(top) == 12
    slugs = [b["slug"] for b in top]
    assert slugs[0] == "visa"
    assert "youtube" in slugs and "nike" in slugs
    assert all(b["name"] and b["thumb"].startswith("https://") for b in top)


def test_home_new_logos(home):
    new = scraper.parse_home_lists(home)["new"]
    assert len(new) == 12
    assert new[0]["slug"] == "troy-trojans"
    assert new[0]["meta"] and "December 2026" in new[0]["meta"]


def test_home_categories_discovered_not_guessed(home):
    cats = scraper.parse_home_lists(home)["categories"]
    by_name = {c["name"]: c["slug"] for c in cats}
    assert by_name["Technology"] == "technology"
    assert by_name["Software"] == "programs"
    assert by_name["Electronics"] == "electronics-logos"
    assert by_name["Hotels"] == "hotel"
    assert by_name["YouTube"] == "youtube-logos"
    assert by_name["Adults"] == "adult"
    assert len(cats) >= 40


# ------------------------------------------------------------ category
def test_tech_category_page(tech):
    data = scraper.parse_category_page(tech, "technology")
    assert data["pages"] == 6
    slugs = [b["slug"] for b in data["brands"]]
    assert "abb" in slugs and "apple" in slugs and "amd" in slugs
    assert len(data["brands"]) >= 60
    apple = next(b for b in data["brands"] if b["slug"] == "apple")
    assert apple["name"] == "Apple"
    assert apple["thumb"].endswith("Apple-Logo-120x67.png")


# ------------------------------------------------------------ brand page
def test_apple_brand_page(apple):
    b = scraper.parse_brand_page(apple, "apple")
    assert b is not None
    assert b["name"] == "Apple"
    assert b["png_dfold"] == "Apple"
    assert b["svg_dfold"] == "Apple_281123"  # suffix scraped, never guessed
    assert b["post_id"] == "944"
    assert b["updated"] == "Oct 26, 2026"
    assert b["category"] == "Technology"
    assert b["category_slug"] == "technology"
    assert b["emblem"] and "Apple-Logo" in b["emblem"]
    assert b["overview"].startswith("Steve Jobs, Steve Wozniak")
    assert [h["era"] for h in b["history"]] == [
        "1976 – 1977", "1977 – 1998", "1998 – today"]
    assert b["source_url"] == "https://logos-world.net/apple-logo/"


def test_404_page_returns_none():
    assert scraper.parse_brand_page(read("_s_apple.html"), "apple") is None
    assert scraper.is_404_page(read("_s_apple.html"))


# ------------------------------------------------------------ file lists
def test_apple_png_files(allpng):
    files = scraper.parse_file_list(allpng, "apple", "png")
    assert len(files) == 48
    first = files[0]
    assert first["file"] == "Apple-Logo-PNG1.png"
    assert first["resolution"] == "770x770"  # Cyrillic х normalised
    assert first["width"] == 770 and first["height"] == 770
    assert first["size_kb"] == 7
    assert first["preview_url"] == (
        "https://logos-world.net/imageup/Apple/Apple-Logo-PNG1.png")
    assert first["download_url"] == (
        "/api/download/apple/png/Apple-Logo-PNG1.png")


def test_apple_svg_files(allsvg):
    files = scraper.parse_file_list(allsvg, "apple", "svg")
    assert len(files) == 12
    assert files[0]["file"] == "Apple_(1).svg"
    assert files[0]["size_kb"] == 5.31
    # SVG listing preview is a .jpg render; the real file stays .svg
    assert files[0]["preview_url"].endswith("Apple_(1).jpg")
    assert files[0]["download_url"] == "/api/download/apple/svg/Apple_(1).svg"
    assert "resolution" not in files[0]


# ------------------------------------------------------------ URL builders
def test_url_builders():
    assert scraper.brand_url("apple") == "https://logos-world.net/apple-logo/"
    assert scraper.brand_slug_from_url("https://logos-world.net/apple-logo/") == "apple"
    assert scraper.brand_slug_from_url("https://logos-world.net/search/") is None
    assert scraper.file_preview_url("imageup", "Apple", "Apple-Logo-PNG1.png") == (
        "https://logos-world.net/imageup/Apple/Apple-Logo-PNG1.png")
    assert scraper.file_preview_url("SVGimage", "Apple_281123", "Apple_(1).svg") == (
        "https://logos-world.net/SVGimage/Apple_281123/Apple_(1).svg")


def test_resolution_and_size_parsing():
    assert scraper.parse_resolution("770х770") == (770, 770)
    assert scraper.parse_resolution("1200x675") == (1200, 675)
    assert scraper.parse_resolution("n/a") == (None, None)
    assert scraper.parse_size_kb("7 kb") == 7
    assert scraper.parse_size_kb("107.77 kb") == 107.77
    assert scraper.parse_size_kb("1.5 mb") == 1536.0
    assert scraper.parse_size_kb("") is None
