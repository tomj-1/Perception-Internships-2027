"""Optional UI smoke test with local Edge and Playwright."""

import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

from test_tracker import report, row, source
from tracker import DB, refresh

server = ThreadingHTTPServer(
    ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory="site")
)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    for width in (375, 1366):
        p = browser.new_page(viewport={"width": width, "height": 850})
        errors = []
        p.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
        a = row()
        b = row(title="Research Intern")
        b[2] = "Munich, Germany"
        b[3] += "2"
        data = refresh({}, report, [(source, a), (source, b)], "2026-11-01T00:00:00Z")
        p.route("**/data.json", lambda r, *, data=data: r.fulfill(json=data))
        p.goto(url)
        p.wait_for_selector("article")
        check = lambda: p.locator("#cards h2").count()
        assert check() == 2
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.select_option("#area", "International")
        assert check() == 1
        p.check("#season")
        assert check() == 0
        p.uncheck("#season")
        p.fill("#query", "Research")
        p.click('button[data-id]:has-text("Applied")')
        p.reload()
        p.select_option("#view", "Applied")
        assert check() == 1
        p.check("#fresh")
        assert check() == 0
        p.click("#health")
        p.wait_for_selector(".source")
        assert not errors, errors
        print(width, "passed")
        p.close()
    if DB.exists():
        p = browser.new_page()
        p.goto(url)
        p.wait_for_selector("article")
        p.click("#health")
        p.wait_for_selector(".source")
        print("Live snapshot sources:", p.locator(".source").count())
    browser.close()
server.shutdown()

