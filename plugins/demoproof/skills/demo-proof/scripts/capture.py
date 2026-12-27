"""Optional local browser adapter. Uses a fresh, unauthenticated browser context."""
from urllib.parse import urlsplit


def local(url):
    u = urlsplit(url)
    return (u.scheme in ("http", "https") and u.hostname in ("127.0.0.1", "localhost", "::1")
            and u.username is None and u.password is None)


def capture(args, dest, assets):
    if args.url and not local(args.url):
        raise ValueError("Only a trusted loopback web application is supported.")
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError as exc:
        raise RuntimeError("Playwright unavailable. Install playwright and Chromium or use --export.") from exc
    phase = "starting Chromium"
    try:
        with sync_playwright() as driver:
            browser = driver.chromium.launch()
            try:
                ctx = browser.new_context(accept_downloads=True, service_workers="block")
                page = ctx.new_page()
                page.set_default_timeout(12000)
                url = (assets/"rides.html").as_uri() if args.sample else args.url
                def route_request(route):
                    target = route.request.url
                    if (args.sample and target == url) or (not args.sample and local(target)):
                        route.continue_()
                    else:
                        route.abort()
                ctx.route("**/*", route_request)
                phase = "opening the local page"
                response = page.goto(url, wait_until="domcontentloaded")
                if response and not response.ok:
                    raise RuntimeError(f"Local server returned HTTP {response.status}.")
                phase = "applying the filter"
                if args.sample:
                    page.locator("#status").select_option(label="Completed")
                    page.locator("#scenario").select_option(value=args.sample)
                    if page.locator("#summary").inner_text() != "2 rides · ₹500":
                        raise RuntimeError("Sample UI did not reach the expected filtered state.")
                elif args.select:
                    page.locator(args.select).select_option(value=args.value)
                phase = "capturing the download"
                with page.expect_download() as event:
                    page.locator(args.button).click()
                event.value.save_as(str(dest))
            finally:
                browser.close()
    except Error as exc:
        raise RuntimeError(f"Playwright failed while {phase}. Check the browser, selectors and app state.") from exc
