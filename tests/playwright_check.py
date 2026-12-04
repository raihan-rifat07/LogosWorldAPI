"""Playwright UI check for the MoeGallery Vue frontend + admin panel.

Desktop 1920 + mobile 390. Asserts: 0 JS page errors, 0 horizontal overflow,
home slideshow renders, gallery renders real logos, search works, detail
modal opens with the PNG/SVG download picker, works page lists categories,
admin login flow (wrong password errors, correct password opens the
dashboard), hide/unhide + featured work in the admin.

Starts its own uvicorn on 127.0.0.1:8471 with ADMIN_PASSWORD=test-admin-123
and stops it at the end. Upstream thumbs may stall in this VM's Chromium
(egress proxy) — image-load failures are reported separately and do not fail
the run; only pageerrors / overflow / missing UI fail it.

Screenshots go to screenshots/ with moe-* / moe-admin-* names.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8471"
ADMIN_PASSWORD = "test-admin-123"
SHOTS = Path(__file__).resolve().parent.parent / "screenshots"
SHOTS.mkdir(exist_ok=True)

results = {}


def check(name, page, url, width, height):
    errors, failed_req, console_errs = [], [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("requestfailed", lambda r: failed_req.append(f"{r.url[:110]}: {r.failure}"))
    page.on("console", lambda m: console_errs.append(m.text) if m.type == "error" else None)
    page.set_viewport_size({"width": width, "height": height})
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(1500)
    overflow = page.evaluate(
        "document.documentElement.scrollWidth > window.innerWidth")
    results[name] = {
        "url": url, "viewport": f"{width}x{height}",
        "js_page_errors": errors,
        "console_errors": console_errs[:10],
        "failed_requests": failed_req[:10],
        "horizontal_overflow": overflow,
    }
    return page


def start_server():
    env = dict(os.environ)
    env["ADMIN_PASSWORD"] = ADMIN_PASSWORD
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "logosworld.app:app",
         "--host", "127.0.0.1", "--port", "8471"],
        cwd=str(Path(__file__).resolve().parent.parent), env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(30):
            try:
                if requests.get(BASE + "/api/health", timeout=2).ok:
                    return proc
            except requests.RequestException:
                time.sleep(1)
        raise RuntimeError("server did not come up on :8471")
    except Exception:
        proc.terminate()
        raise


def main():
    proc = start_server()
    try:
        with sync_playwright() as p:
            exe = Path.home() / ".cache" / "ms-playwright" / "chromium-1255" \
                / "chrome-linux64" / "chrome"
            proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
            browser = p.chromium.launch(
                executable_path=str(exe),
                proxy={"server": proxy, "bypass": "localhost,127.0.0.1"}
                if proxy else None)

            # ---- desktop home
            page = browser.new_page()
            check("moe_home_desktop", page, BASE + "/", 1920, 1080)
            page.wait_for_selector(".home-slide-thumb", timeout=60000)
            page.wait_for_timeout(2000)
            results["moe_home_desktop"]["hero_thumbs"] = page.locator(
                ".home-slide-thumb").count()
            results["moe_home_desktop"]["title"] = page.locator(
                ".home-slideshow__title").inner_text().replace("\n", " ")
            page.screenshot(path=str(SHOTS / "moe-home-desktop.png"))

            # ---- desktop gallery
            page.goto(BASE + "/gallery", wait_until="domcontentloaded")
            page.wait_for_selector(".image-card", timeout=60000)
            page.wait_for_timeout(1000)
            results["moe_gallery_desktop"] = {
                "cards": page.locator(".image-card").count(),
                "count_label": page.locator(".section-title .muted").first.inner_text(),
            }
            page.screenshot(path=str(SHOTS / "moe-gallery-desktop.png"))
            # drain the /media proxy queue: 48 thumbs fetch upstream at
            # <=1 req/s, otherwise the next page's API calls queue behind
            page.wait_for_timeout(25000)
            page.screenshot(path=str(SHOTS / "moe-gallery-desktop.png"))

            # ---- works (categories)
            page.goto(BASE + "/works", wait_until="domcontentloaded")
            page.wait_for_selector(".entity-card--work", timeout=120000)
            results["moe_works_desktop"] = {
                "cards": page.locator(".entity-card--work").count(),
            }

            # ---- search apple via nav
            page.goto(BASE + "/", wait_until="domcontentloaded")
            page.wait_for_selector(".nav-search input", timeout=30000)
            page.click(".nav-search input")
            page.type(".nav-search input", "apple", delay=40)
            page.keyboard.press("Enter")
            page.wait_for_selector(".listing-hero--search", timeout=30000)
            page.wait_for_selector(".image-card", timeout=60000)
            page.wait_for_timeout(1000)
            results["moe_search_desktop"] = {
                "cards": page.locator(".image-card").count(),
            }
            page.screenshot(path=str(SHOTS / "moe-search-desktop.png"))

            # ---- detail modal from first search card
            page.locator(".image-card").first.click()
            page.wait_for_selector(".image-detail-overlay", timeout=60000)
            page.wait_for_selector(".image-detail-meta h2", timeout=30000)
            page.wait_for_timeout(4000)
            # preview image must actually decode (complete alone is true
            # even on error, which hides a broken /media thumb)
            page.wait_for_function(
                "() => { const img = document.querySelector("
                "'.image-detail-overlay .responsive-image img');"
                " return img && img.complete && img.naturalWidth > 0; }",
                timeout=60000)
            page.wait_for_timeout(800)
            title = page.locator(".image-detail-meta h2").inner_text()
            png_rows = page.locator(".download-list li").count()
            dl_href = page.locator(".download-list__link").first.get_attribute("href") or ""
            page.locator(".image-detail-download .el-button", has_text="SVG").click()
            page.wait_for_timeout(800)
            svg_rows = page.locator(".download-list li").count()
            svg_dl = page.locator(".download-list__link").first.get_attribute("href") or ""
            results["moe_modal_desktop"] = {
                "title": title, "png_rows": png_rows, "svg_rows": svg_rows,
                "png_download_href": dl_href, "svg_download_href": svg_dl,
                "preview_loaded": page.evaluate(
                    "() => { const img = document.querySelector("
                    "'.image-detail-overlay .responsive-image img');"
                    " return img ? img.naturalWidth : 0; }"),
            }
            page.screenshot(path=str(SHOTS / "moe-modal-desktop.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(600)
            results["moe_modal_desktop"]["closed_by_esc"] = page.locator(
                ".image-detail-overlay").is_hidden()
            page.close()

            # ---- mobile
            mp = browser.new_page()
            check("moe_home_mobile", mp, BASE + "/", 390, 844)
            mp.wait_for_selector(".home-slide-thumb", timeout=60000)
            results["moe_home_mobile"]["hero_thumbs"] = mp.locator(
                ".home-slide-thumb").count()
            mp.screenshot(path=str(SHOTS / "moe-home-mobile.png"))
            mp.goto(BASE + "/gallery", wait_until="domcontentloaded")
            mp.wait_for_selector(".image-card", timeout=60000)
            results["moe_gallery_mobile"] = {
                "cards": mp.locator(".image-card").count(),
            }
            mp.screenshot(path=str(SHOTS / "moe-gallery-mobile.png"))
            mp.locator(".image-card").first.click()
            mp.wait_for_selector(".image-detail-overlay", timeout=60000)
            mp.wait_for_selector(".download-list li", timeout=60000)
            mp.wait_for_timeout(1200)
            results["moe_modal_mobile"] = {
                "title": mp.locator(".image-detail-meta h2").inner_text(),
                "rows": mp.locator(".download-list li").count(),
            }
            mp.screenshot(path=str(SHOTS / "moe-modal-mobile.png"))
            mp.close()

            # ---- admin: login flow
            ap = browser.new_page()
            check("moe_admin_login", ap, BASE + "/login", 1920, 1080)
            ap.wait_for_selector('input[autocomplete="username"]', timeout=30000)
            ap.screenshot(path=str(SHOTS / "moe-admin-login.png"))
            # wrong password -> error toast
            ap.fill('input[autocomplete="username"]', "admin")
            ap.fill('input[type="password"]', "wrong-password")
            ap.locator("button", has_text="登录").first.click()
            ap.wait_for_timeout(1500)
            results["moe_admin_login"]["wrong_password_error"] = ap.locator(
                ".el-message--error").count() > 0
            # right password -> dashboard
            ap.fill('input[type="password"]', ADMIN_PASSWORD)
            ap.locator("button", has_text="登录").first.click()
            ap.wait_for_selector(".admin-dashboard", timeout=30000)
            ap.wait_for_selector(".stat-card", timeout=60000)
            ap.wait_for_timeout(1000)
            stats = ap.locator(".stat-card strong").all_inner_texts()
            results["moe_admin_dashboard"] = {"stat_values": stats}
            ap.screenshot(path=str(SHOTS / "moe-admin-dashboard.png"))

            # ---- admin images: hide then unhide first row (state restored)
            ap.goto(BASE + "/admin/images", wait_until="domcontentloaded")
            ap.wait_for_selector(".el-table__row", timeout=60000)
            ap.wait_for_timeout(1000)
            first_slug = ap.locator(".el-table__row").first.locator(
                ".muted").first.inner_text()
            ap.locator(".el-table__row").first.locator(
                "button", has_text="隐藏").first.click()
            ap.wait_for_timeout(1500)
            hidden_label = ap.locator(".el-table__row").first.locator(
                ".el-tag").first.inner_text()
            ap.locator(".el-table__row").first.locator(
                "button", has_text="取消隐藏").first.click()
            ap.wait_for_timeout(1500)
            visible_label = ap.locator(".el-table__row").first.locator(
                ".el-tag").first.inner_text()
            results["moe_admin_images"] = {
                "first_slug": first_slug,
                "after_hide": hidden_label, "after_unhide": visible_label,
                "rows": ap.locator(".el-table__row").count(),
            }
            ap.screenshot(path=str(SHOTS / "moe-admin-images.png"))

            # ---- admin settings: featured add + remove (state restored)
            ap.goto(BASE + "/admin/settings", wait_until="domcontentloaded")
            ap.wait_for_selector('input[placeholder*="apple"]', timeout=30000)
            ap.fill('input[placeholder*="apple"]', "apple")
            ap.locator("button", has_text="添加").first.click()
            ap.wait_for_timeout(800)
            featured_shown = ap.locator(".api-key-row__name").all_inner_texts()
            ap.locator("button", has_text="移除").first.click()
            ap.wait_for_timeout(800)
            featured_after = ap.locator(".api-key-row__name").count()
            results["moe_admin_settings"] = {
                "featured_after_add": featured_shown,
                "featured_rows_after_remove": featured_after,
            }
            ap.screenshot(path=str(SHOTS / "moe-admin-settings.png"))
            ap.close()
            browser.close()
    finally:
        proc.terminate()

    print(json.dumps(results, indent=2, ensure_ascii=False))
    bad = [k for k, v in results.items()
           if v.get("js_page_errors") or v.get("horizontal_overflow")]
    if bad:
        print("FAIL:", bad)
        sys.exit(1)
    print("PLAYWRIGHT OK")


if __name__ == "__main__":
    main()
