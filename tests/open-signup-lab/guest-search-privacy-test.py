"""Offline guest search probe. Run with Python Playwright and Chromium.
Uses synthetic results and an unavailable auth configuration. No live endpoints.
"""
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "https://opportune.invalid"
MARKER = "guestprobe18462"
TITLE = "가상공고검사 " + MARKER
INDEX = {"schemaVersion": 1, "totalCount": 1, "detailShards": {},
         "updatedAt": "2026-12-26T00:00:00Z",
         "data": [{"서비스ID": "test001", "서비스명": TITLE, "서비스분야": "교육"}]}


def check(browser):
    context = browser.new_context(service_workers="block")
    page = context.new_page()
    errors, requests, snapshots = [], [], []
    context.route_web_socket("**/*", lambda ws: (errors.append("unexpected websocket"), ws.close()))
    page.on("framenavigated", lambda frame: snapshots.append(frame.url))
    page.on("pageerror", lambda error: errors.append(str(error)))

    def serve(route):
        request = route.request
        parsed = urlsplit(request.url)
        requests.append((request.url, request.post_data_buffer or b"", request.headers))
        if parsed.netloc != "opportune.invalid" or parsed.scheme != "https":
            return route.abort()
        if parsed.path == "/":
            return route.fulfill(path=ROOT / "index.html", content_type="text/html; charset=utf-8")
        if parsed.path == "/lite/index.json":
            return route.fulfill(json=INDEX)
        if parsed.path.startswith("/web/") and parsed.path.endswith(".mjs"):
            path = (ROOT / parsed.path[1:]).resolve()
            if path.is_relative_to(ROOT / "web") and path.is_file():
                return route.fulfill(path=path, content_type="text/javascript")
        return route.fulfill(status=404, body="")

    context.route("**/*", serve)
    page.goto(ORIGIN)
    expect(page.locator("#homeCount")).to_contain_text("1건")
    page.wait_for_load_state("networkidle")
    if not any(url.endswith("/lite/index.json") for url, _, _ in requests):
        raise AssertionError("Request interception was not exercised")
    initial = len(requests)

    def snapshot():
        snapshots.append(page.evaluate("JSON.stringify([location.href,localStorage,sessionStorage])"))

    page.locator("#homeQuery").fill(MARKER)
    page.locator("#homeQuery").press("Enter")
    expect(page.locator("#q")).to_have_value(MARKER)
    expect(page.locator("#results h2")).to_have_text(TITLE)
    expect(page.locator("#results h2 mark").first).to_be_visible()
    snapshot()
    page.locator("#q").fill("missingprobe18462")
    expect(page.locator("#results")).to_contain_text("검색 결과가 없습니다")
    snapshot()
    page.locator("#q").fill("가상공고검사")
    expect(page.locator("#results h2")).to_have_text(TITLE)
    expect(page.locator("#results h2 mark").first).to_have_text("가상공고검사")
    page.wait_for_timeout(600)
    page.wait_for_load_state("networkidle")
    snapshot()
    for token in (MARKER, "missingprobe18462", "가상공고검사"):
        if any(token in unquote(item) for item in snapshots) or any(
            token in unquote(url + str(headers) + body.decode(errors="replace"))
            for url, body, headers in requests
        ):
            raise AssertionError("Synthetic search marker found in request, URL or web storage")
    if len(requests) != initial:
        raise AssertionError(f"Unexpected search-time HTTP requests: {len(requests)-initial}")
    if errors:
        raise AssertionError(errors)
    context.close()
    print("PASS guest search: matching and empty results, zero new HTTP requests, no URL/storage markers")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            check(browser)
        finally:
            browser.close()
