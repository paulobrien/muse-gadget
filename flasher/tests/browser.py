"""Smoke-test the built site in an isolated Chromium profile without hardware."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8765/"
HERE = Path(__file__).resolve().parents[1]


def check():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page()
        errors = []
        requests = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: requests.append(req.url))
        page.add_init_script("""
          Object.defineProperty(navigator, 'serial', {value: {
            addEventListener() {},
            requestPort() { throw new DOMException('Cancelled', 'NotFoundError') }
          }})
          window.showSaveFilePicker = () => { throw Error('unexpected picker') }
        """)
        page.goto(URL)
        page.wait_for_timeout(300)
        assert not errors, errors
        for width, height in ((1320, 850), (390, 844)):
            page.set_viewport_size(dict(width=width, height=height))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if "--screens" in sys.argv:
                page.screenshot(path=str(HERE / ".stage" / f"preview-{width}.png"), full_page=True)
        assert page.get_by_text("In testing").count() == 2
        assert page.locator("#connect").is_disabled()
        page.locator("#revision").check()
        assert page.locator("#connect").is_enabled()
        page.locator("#connect").click()
        assert page.locator("#connect").is_enabled()
        assert page.locator("#error").is_hidden()
        assert page.locator("#write").is_hidden()
        assert not errors, errors
        assert all(url.startswith(URL) for url in requests)
        assert page.request.get(URL + "README.md").status == 404
        assert page.request.get(URL + ".git/config").status == 404
        assert page.request.get(URL + "manifest.json").status == 404
        # Simulate only inside this isolated page. Never connect to a real port.
        bundle = (HERE / "dist/installer.js").read_text(encoding="utf-8")
        simulated = (HERE / "tests/simulated-port.js").read_text(encoding="utf-8")
        page.route(URL + "installer.js", lambda r: r.fulfill(
            content_type="text/javascript", body=bundle + "\n" + simulated))
        page.reload()
        assert page.evaluate("window.checkSplitFrame()")
        page.locator("#revision").check()
        page.locator("#connect").click()
        page.locator("#save").click(timeout=5000)
        page.locator("#confirm").wait_for(timeout=10000)
        assert not page.evaluate("window.writes")
        assert page.locator("#write").is_disabled()
        page.evaluate("window.badBoot = true")
        page.locator("#confirm").check()
        page.locator("#write").click()
        page.locator("#retry").wait_for(timeout=15000)
        assert page.locator("#token").is_hidden()
        page.evaluate("window.badBoot = false")
        page.locator("#retry").click()
        page.locator("#token").wait_for(timeout=5000)
        assert page.evaluate("window.writes") == [0x20000, 0x1d000, 0x10000, 0]
        page.locator("#token").fill("mgst" + "_" + "A" * 43)
        page.locator("#send").click()
        page.get_by_text("Token saved.", exact=False).wait_for(timeout=5000)
        assert page.locator("#token").input_value() == ""
        assert page.evaluate("localStorage.length + sessionStorage.length") == 0
        page.goto(URL + "#reinstall")
        page.reload()
        page.locator("#revision").check()
        page.locator("#connect").click()
        page.locator("#save").click()
        page.locator("#held").wait_for(timeout=10000)
        assert not page.evaluate("window.writes")
        assert page.locator("#write").is_hidden()
        page.reload()
        page.evaluate("window.prepareNote()")
        page.locator("#revision").check()
        page.locator("#connect").click()
        page.locator("#reuse").click()
        page.locator("#confirm").wait_for(timeout=10000)
        assert page.locator("#write").inner_text() == "Reinstall app only"
        assert page.locator("#write").is_disabled()
        page.locator("#confirm").check()
        page.locator("#write").click()
        page.locator("#preserved").wait_for(timeout=15000)
        assert page.evaluate("window.writes") == [0x20000]
        assert not errors, errors
        assert all(url.startswith(URL) for url in requests)
        browser.close()
        print("Layouts, isolation, split USB checksums, backup, normal install, app-only checks and token passed.")


if __name__ == "__main__":
    check()
