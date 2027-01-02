"""Smoke-test the built site in an isolated Chromium profile without hardware."""
import sys
import hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright

HOSTED = "--hosted" in sys.argv
PREVIEW = HOSTED or "--preview" in sys.argv
URL = "https://muse-gadget-flasher.pages.dev/" if HOSTED else "http://127.0.0.1:8765/"
HERE = Path(__file__).resolve().parents[1]
SITE = HERE / ".stage/preview/site" if PREVIEW else HERE / "dist"


def check(round_board=False, dongle=False):
    model = "pocket-dongle-s3" if dongle else "s3-175c" if round_board else "s3-18"
    start = URL + ("?board=" + model if round_board or dongle else "")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page()
        if PREVIEW and not HOSTED:
            def staged(route):
                name = route.request.url[len(URL):].split("?", 1)[0] or "index.html"
                file = SITE / name
                if file.is_file() and file.parent == SITE:
                    route.fulfill(path=file, **({"content_type": "text/javascript"} if file.suffix == ".js" else {}))
                else:
                    route.fulfill(status=404)
            page.route(URL + "**", staged)
        errors = []
        requests = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: requests.append(req.url))
        page.add_init_script("""
          Object.defineProperty(navigator, 'serial', {value: {
            addEventListener() {},
            requestPort() { throw new DOMException('Cancelled', 'NotFoundError') }
          }})
          window.showDirectoryPicker = () => { throw Error('unexpected picker') }
        """)
        if dongle:
            page.goto(start + "#wake")
            assert page.locator("#connect").is_disabled()
            assert page.locator("#avatars").is_hidden()
            assert page.locator("#error").is_visible()
        else:
            page.goto(start + "#wake")
            page.locator("#examples").wait_for(state="visible", timeout=5000)
            assert ("1.75C" if round_board else "1.8") in page.locator("#pairedModel").inner_text()
            assert page.locator("#write").is_hidden() and page.locator("#connect").is_hidden()
            assert not errors, errors
            page.goto(start + "#voice-notes")
            page.reload()
            page.locator("#noteText").wait_for(state="visible", timeout=5000)
        page.goto(start)
        page.reload()  # Removing a fragment alone leaves the settings panel open.
        page.wait_for_timeout(300)
        if PREVIEW:
            assert page.locator("#preview").is_visible()
            assert ("Home Link" if dongle else "Public preview") in page.locator("#version").inner_text()
            if "--round-termination-25" in sys.argv:
                assert ("25 mA" in page.locator("#preview").inner_text()) == round_board
        if HOSTED:
            assert page.evaluate("window.isSecureContext && document.featurePolicy.allowsFeature('serial')")
        assert not errors, errors
        for width, height in ((1320, 850), (390, 844)):
            page.set_viewport_size(dict(width=width, height=height))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if "--screens" in sys.argv:
                page.screenshot(path=str(HERE / ".stage" / f"preview-{width}-{model}.png"), full_page=True)
        assert page.locator('[data-board="pocket-dongle-s3"]').is_visible() == PREVIEW
        assert page.locator("html").get_attribute("data-theme") == "fun"
        page.locator('[data-mode="dark"]').click()
        assert page.locator("html").evaluate("el=>el.classList.contains('dark')")
        page.locator('[data-mode="auto"]').click()
        assert page.locator('.model[aria-pressed="true"]').get_attribute('data-board') == model
        assert ("Pocket-Dongle" if dongle else "1.75C" if round_board else "1.8") in page.locator('#marking').inner_text()
        if round_board:
            page.locator("#revision").check()
            page.locator('[data-board="s3-18"]').click()
            page.wait_for_url(URL + "?board=s3-18")
            assert page.locator("#connect").is_disabled()
            page.locator('[data-board="s3-175c"]').click()
            page.wait_for_url(start)
            assert not page.locator("#revision").is_checked()
        assert page.locator("#connect").is_disabled()
        page.locator("#revision").check()
        assert page.locator("#connect").is_enabled()
        page.locator("#connect").click()
        assert page.locator("#connect").is_enabled()
        assert page.locator("#error").is_hidden()
        assert page.locator("#write").is_hidden()
        assert not errors, errors
        assert all(url.startswith(URL) for url in requests)
        if HOSTED or not PREVIEW:
            for path in ["README.md", ".git/config", "manifest.json"]:
                response = page.request.get(URL + path)
                assert response.status == 404, (path, response.status)
        # Simulate only inside this isolated page. Never connect to a real port.
        bundle = (SITE / "installer.js").read_text(encoding="utf-8")
        simulated = (HERE / "tests/simulated-port.js").read_text(encoding="utf-8")
        def simulated_loader(route):
            if HOSTED:
                assert route.fetch().body() == bundle.encode()
            route.fulfill(content_type="text/javascript", body=bundle + "\n" + simulated)
        page.route(URL + "installer.js", simulated_loader)
        if not dongle:
            page.goto(start + "#wake")
            page.reload()
            # Feed Chrome's real MediaRecorder from Web Audio, never the host microphone.
            page.evaluate("""() => {
              const context = new AudioContext()
              window.testTracks = []
              navigator.mediaDevices.getUserMedia = async () => {
                await context.resume()
                const dst = context.createMediaStreamDestination()
                const tone = context.createOscillator()
                tone.connect(dst)
                const t = context.currentTime + .4
                tone.frequency.setValueAtTime(300, t)
                tone.frequency.linearRampToValueAtTime(900, t + .9)
                tone.start(t)
                tone.stop(t + .9)
                window.testTracks.push(...dst.stream.getTracks())
                return dst.stream
              }
            }""")
            page.locator("#record").click()
            page.locator("#takeStatus").filter(has_text="Speak now").wait_for(timeout=5000)
            page.locator("#record").click()
            assert page.evaluate("testTracks.length === 1 && testTracks[0].readyState === 'ended'")
            for n in range(1, 5):
                page.locator("#record").click()
                page.locator("#capture .done").nth(n-1).wait_for(timeout=7500)
            assert page.evaluate("testTracks.length === 5 && testTracks.every(t => t.readyState === 'ended')")
            assert page.locator("#phrase").is_enabled()
            assert all(url.startswith(URL) for url in requests)
            page.locator("#phrase").click()
            page.locator("#avatarResult").filter(has_text="enable My phrase").wait_for(timeout=8000)
            assert page.locator("#phrase").is_disabled() and page.locator("#capture .done").count() == 0
            assert not errors, errors
            if "--settings-only" in sys.argv:
                browser.close()
                print("Settings links, microphone cancellation, recording and USB phrase setup passed.", model)
                return
        page.goto(start)
        page.reload()
        assert page.evaluate("window.checkSplitFrame()")
        page.locator("#revision").check()
        page.locator("#connect").click()
        page.locator("#save").click(timeout=5000)
        page.locator("#confirm").wait_for(timeout=25000)
        assert page.locator("#filename").inner_text().startswith("private-" + model + "-")
        assert not page.evaluate("window.writes")
        assert page.evaluate("window.testBackupSize()") == (32 if round_board else 16) * 1024 * 1024
        assert page.locator("#write").is_disabled()
        page.evaluate("window.badBoot = true")
        if not HOSTED:
            # Simulate an edge timeout before a successful download.
            page.route(URL + "*.bin", lambda route: route.fulfill(status=522), times=1)
        page.locator("#confirm").check()
        page.locator("#write").click()
        page.locator("#retry").wait_for(timeout=45000)
        assert page.locator("#token").is_hidden()
        page.evaluate("window.badBoot = false")
        page.locator("#retry").click()
        page.locator("#token").wait_for(timeout=5000)
        assert page.evaluate("window.writes") == ([0x20000, 0x19000, 0x17000, 0x10000, 0] if dongle else [0x20000, 0x1d000, 0x10000, 0])
        page.locator("#token").fill("mgst" + "_" + "A" * 43)
        page.locator("#send").click()
        page.get_by_text("Token saved.", exact=False).wait_for(timeout=5000)
        assert page.locator("#token").input_value() == ""
        assert page.evaluate("localStorage.length + sessionStorage.length") == 0
        if dongle:
            assert "BOOT" in page.locator("#pair").inner_text()
            assert page.locator("#afterPair").is_hidden()
            assert not errors, errors
            browser.close()
            print("Pocket-Dongle backup, five writes, boot retry and pairing passed.")
            return
        page.goto(start + "#reinstall")
        page.reload()
        page.locator("#revision").check()
        page.locator("#connect").click()
        page.locator("#save").click()
        page.locator("#held").wait_for(timeout=25000)
        assert not page.evaluate("window.writes")
        assert page.locator("#write").is_hidden()
        page.reload()
        page.evaluate("window.prepareNote()")
        page.locator("#revision").check()
        page.locator("#connect").click()
        page.locator("#reuse").click()
        page.locator("#confirm").wait_for(timeout=25000)
        assert page.locator("#write").inner_text() == "Reinstall app only"
        assert page.locator("#write").is_disabled()
        page.locator("#confirm").check()
        page.locator("#write").click()
        page.locator("#preserved").wait_for(timeout=45000)
        assert page.evaluate("window.writes") == [0x20000]
        assert not errors, errors
        assert all(url.startswith(URL) for url in requests)
        page.locator("#afterPair").click()
        page.locator("#change").check()
        page.locator("#apply").click()
        page.get_by_text("Automatic updates are off.", exact=False).wait_for(timeout=5000)
        assert page.evaluate("window.disabledSync")
        page.locator("#leave").click()
        page.locator("#avatars").click()
        page.evaluate("window.wrongModel = true")
        page.locator("#syncClock").click()
        page.get_by_text("Connect a paired", exact=False).wait_for(timeout=5000)
        assert not page.evaluate("window.clockSet")
        page.evaluate("window.wrongModel = false; window.disabledSync = false")
        page.locator("#syncClock").click()
        page.get_by_text("Clock set to", exact=False).wait_for(timeout=5000)
        assert page.evaluate("""() => {
            const [time, offset] = window.clockSet.split('=')[1].split(',').map(Number)
            return !window.disabledSync && Math.abs(time - Date.now()/1000) < 5 && offset === -new Date().getTimezoneOffset()
        }""")
        page.get_by_text("Voice Note instructions", exact=True).click()
        page.locator("#noteText").fill('Summarise "decisions" in French')
        page.locator("#instructions").click()
        page.get_by_text("Instructions saved", exact=False).wait_for(timeout=5000)
        assert bytes.fromhex(page.evaluate("window.noteHex")).decode() == 'Summarise "decisions" in French'
        page.locator("#resetInstructions").click()
        page.get_by_text("Restored transcript", exact=False).wait_for(timeout=5000)
        assert page.evaluate("window.noteHex") == ""
        page.locator("summary").filter(has_text="Personal wake phrase").click()
        import io, math, wave, struct
        clip = io.BytesIO()
        with wave.open(clip, "wb") as wav:
            wav.setparams((1,2,16000,0,"NONE",""))
            wav.writeframes(b"".join(struct.pack("<h",int(9800*math.sin(.07*i+.000001*i*i))) for i in range(16000)))
        page.locator("#examples").set_input_files([
            dict(name=f"take{i}.wav",mimeType="audio/wav",buffer=clip.getvalue()) for i in range(4)])
        page.locator("#phrase").click()
        page.locator("#avatarResult").filter(has_text="enable My phrase").wait_for(timeout=8000)
        assert 580 <= page.evaluate("window.gotBytes") <= 3244
        assert not page.evaluate("window.disabledSync")
        page.locator("#resetPhrase").click()
        page.locator("#avatarResult").filter(has_text="enable Hey Muse").wait_for(timeout=5000)
        page.locator("input[value=own]").check()
        page.locator("#hostname").fill("https://muse-avatar-sync.example.workers.dev/bad")
        page.locator("#serviceKey").fill("11"*32)
        page.locator("#change").check()
        assert page.locator("#apply").is_disabled()
        page.locator("#hostname").fill("https://muse-avatar-sync.example.workers.dev/")
        page.locator("#change").check()
        page.locator("#apply").click()
        page.get_by_text("Settings saved.", exact=False).wait_for(timeout=5000)
        assert page.locator("#serviceKey").input_value() == ""
        assert page.evaluate("window.provisioned.digest") == hashlib.sha256(b'11'*32).hexdigest()
        assert all(url.startswith(URL) for url in requests)
        redeemed = []
        endpoint = "https://muse-avatar-sync.example.workers.dev/v1/invites/redeem"
        def fake_cloud(route):
            req = route.request
            if req.method == "POST":
                assert req.headers["authorization"] == "Bearer "+"aa"*24
                redeemed.append(req.post_data)
            route.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*",
                          "Access-Control-Allow-Headers":"authorization,content-type",
                          "Access-Control-Allow-Methods":"POST"})
        page.context.route(endpoint, fake_cloud)
        page.locator("input[value=guest]").check()
        page.locator("#invite").fill("M1.example."+"aa"*24)
        page.locator("#change").check()
        page.evaluate("window.wrongModel = true")
        page.locator("#apply").click()
        page.get_by_text("Connect a paired",exact=False).wait_for(timeout=5000)
        assert not redeemed
        page.evaluate("window.wrongModel = false; window.unpaired = true")
        page.locator("#apply").click()
        page.get_by_text("Connect a paired",exact=False).wait_for(timeout=5000)
        assert not redeemed
        page.evaluate("window.unpaired = false; window.rejectSetup = true")
        page.locator("#apply").click()
        page.get_by_text("Setup was rejected",exact=False).wait_for(timeout=6500)
        page.evaluate("window.rejectSetup = false")
        page.locator("#apply").click()
        page.get_by_text("Settings saved.",exact=False).wait_for(timeout=6500)
        assert redeemed == [page.evaluate("window.provisioned.digest")]*2
        assert page.locator("#invite").input_value() == ""
        assert page.evaluate("localStorage.length + sessionStorage.length") == 0
        assert page.evaluate("window.writes") == [0x20000]
        assert all(url.startswith(URL) or url == endpoint for url in requests)
        page.goto(start + "#verify")
        page.reload()
        page.evaluate("window.prepareNote()")
        page.locator("#revision").check()
        page.locator("#connect").click()
        page.get_by_text("Read-only checks passed").wait_for(timeout=25000)
        assert page.evaluate("window.writes") == []
        assert page.locator("#write").is_hidden() and page.locator("#setup").is_hidden()
        assert not errors, errors
        browser.close()
        print("Backup, split USB checksums, both installs, read-only mode, token and all avatar modes passed.")


if __name__ == "__main__":
    if "--dongle" not in sys.argv:
        check()
        if PREVIEW:
            check(True)
    if PREVIEW and "--settings-only" not in sys.argv:
        check(dongle=True)
