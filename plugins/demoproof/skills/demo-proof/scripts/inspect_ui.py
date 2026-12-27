"""Probe a trusted loopback page without clicking, signing in or saving screenshots."""
import json
from pathlib import Path
import sys
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
from capture import local


def probe(url):
    if not local(url):
        raise ValueError("Use a trusted localhost or loopback URL.")
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError as exc:
        raise RuntimeError("Install Python Playwright and Chromium or use the host browser for manual checks.") from exc
    code = Path(__file__).with_name("layout.js").read_text(encoding="utf-8")
    rows = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                for width in (390, 768, 1440):
                    ctx = browser.new_context(viewport={"width":width,"height":900},service_workers="block")
                    ctx.route("**/*",lambda route: route.continue_() if local(route.request.url) else route.abort())
                    page = ctx.new_page()
                    errors = []
                    page.on("pageerror",lambda err: errors.append(1))
                    response = page.goto(url,wait_until="load",timeout=15000)
                    if not response or not response.ok:
                        raise RuntimeError("The local page did not return a successful response.")
                    page.wait_for_timeout(300)
                    row = page.evaluate(code)
                    row["requestedWidth"] = width
                    row["pageErrors"] = len(errors)
                    rows.append(row)
                    ctx.close()
            finally:
                browser.close()
    except Error as exc:
        raise RuntimeError("Browser launch or inspection failed. Check Chromium and the local server.") from exc
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    args = parser.parse_args()
    try:
        rows = probe(args.url)
        print(json.dumps(rows,indent=2))
        sys.exit(int(any(row["review"] or row["pageErrors"] for row in rows)))
    except (RuntimeError,ValueError,OSError) as exc:
        print("BLOCKED - "+str(exc),file=sys.stderr)
        sys.exit(2)
