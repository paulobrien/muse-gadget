"""Prepare an allowlisted static Pages deployment and check the published bytes."""
import argparse
import hashlib
import json
import re
import time
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "sdk/esp32"
STAGE = HERE / ".stage/preview"
BASE = "https://muse-gadget-flasher.pages.dev/"
MAIN_CSP = ("default-src 'none'; script-src 'self'; worker-src 'self'; style-src 'self'; "
            "img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
INVITE_CSP = "default-src 'none'; connect-src https://*.workers.dev/v1/invites/redeem"
HEADERS = f"""/*
  Cache-Control: no-store, no-transform
  Permissions-Policy: serial=(self)
  Referrer-Policy: no-referrer
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Cross-Origin-Resource-Policy: same-origin
  X-Robots-Tag: noindex, nofollow
  ! Access-Control-Allow-Origin
/
  Content-Security-Policy: {MAIN_CSP}
/index.html
  Content-Security-Policy: {MAIN_CSP}
/redeem.js
  Content-Security-Policy: {INVITE_CSP}
"""


def notices():
    yield "Community Wi-Fi preview. Modified for S3-18 V2 and S3-175C. Source https://github.com/paulobrien/muse-gadget"
    for folder in [PROJECT / "licenses", PROJECT / "managed_components"]:
        for file in sorted(folder.glob("*.txt" if folder.name == "licenses" else "*/*")):
            if not file.is_file() or (folder.name == "managed_components" and
                    file.stem.lower() not in {"license", "licence", "copying", "copyrights", "notice"}):
                continue
            yield file.relative_to(PROJECT).as_posix() + "\n" + file.read_text(encoding="utf-8", errors="replace")
    yield (PROJECT / "main/pixel_font.c").read_text(encoding="utf-8").split("*/", 1)[0] + "*/"
    for name in ["LICENSE", "components/lwip/lwip/COPYING", "components/freertos/FreeRTOS-Kernel/LICENSE.md",
                 "components/mbedtls/mbedtls/LICENSE", "components/wpa_supplicant/COPYING"]:
        yield "ESP-IDF " + name + "\n" + (Path.home() / "esp/idf603" / name).read_text(encoding="utf-8")


def finish(site, profiles):
    (site / "_headers").write_text(HEADERS, encoding="utf-8")
    (site / "404.html").write_text('<!doctype html><title>Not found</title><a href="/">Return to installer</a>', encoding="utf-8")
    with (site / "notices.txt").open("a", encoding="utf-8") as out:
        out.write("\n\n" + "\n\n".join(notices()) + "\n")
    check(site, profiles)


def check(site, profiles):
    from release import validate_release
    targets = {"s3-18": 16, "s3-175c": 32}
    import pocket
    if set(profiles) != set(targets) | {pocket.BOARD} or profiles.get(pocket.BOARD) != pocket.PROFILE:
        raise SystemExit("Unexpected public board list")
    files = {"index.html", "installer.js", "redeem.js", "device.svg", "style.css", "notices.txt", "404.html", "_headers"}
    files.update({"pds.css", "theme.js", "screen-home.png"})
    pocket.check_parts(site)
    files.update(part["path"] for part in pocket.PROFILE["parts"])
    for board, size in targets.items():
        manifest = profiles[board]
        if (manifest["channel"] != "community-preview" or manifest["board"] != board or
                manifest["flash_mb"] != size or manifest["profile"] != "wifi-conversation" or
                [p["offset"] for p in manifest["parts"]] != [0, 0x10000, 0x1d000, 0x20000]):
            raise SystemExit("Wrong release profile")
        # The partition table and empty OTA data are shared by both builds.
        seen = set()
        for part in manifest["parts"]:
            name = part["path"]
            if (not re.fullmatch(r"[0-9a-f]{64}\.bin", name) or name in seen or
                    name != part["sha256"] + ".bin" or (site / name).stat().st_size != part["size"]):
                raise SystemExit("Invalid public firmware part")
            seen.add(name)
            files.add(name)
        feed = board + ".ota"
        files.add(feed)
        app = site / manifest["parts"][-1]["path"]
        cutoff = manifest.get("guardedTerminationMa")
        if cutoff is not None and (cutoff != 25 or board != "s3-175c"):
            raise SystemExit("Unexpected charger profile")
        if (b"25 mA termination enabled and verified" in app.read_bytes()) != (cutoff == 25):
            raise SystemExit("Charger profile does not match installer notice")
        validate_release(board, manifest["version"], app.read_bytes(), (site / feed).read_bytes())
    if site.is_symlink() or {f.name for f in site.iterdir()} != files:
        raise SystemExit("Unexpected deployment directory contents")
    if (site / "_headers").read_text(encoding="utf-8") != HEADERS:
        raise SystemExit("Wrong Pages policy")
    private = Path.home() / "AppData/Local/MuseGadget/AnimationSync"
    blocked = []
    if (private / "host.txt").exists():
        blocked.append((private / "host.txt").read_text().strip().encode())
    for name, key in [("worker.json", "DEVICE_KEY"), ("invites.local.json", "ADMIN_KEY")]:
        if (private / name).exists():
            blocked.append(json.loads((private / name).read_text(encoding="utf-8-sig"))[key].encode())
    for path in site.iterdir():
        if path.is_symlink() or not path.is_file():
            raise SystemExit("Only regular files may be deployed")
        data = path.read_bytes()
        if path.suffix == ".bin" and hashlib.sha256(data).hexdigest() != path.stem:
            raise SystemExit("Firmware checksum failure")
        # Crypto libraries include standalone PEM marker strings terminated by NUL.
        if (any(secret in data for secret in blocked) or
                re.search(rb"(?i)[a-z]:[\\/]+users[\\/]|/(?:home|Users)/[^/\x00]+/|mgst_[a-z0-9_-]{43}|"
                          rb"\bM1\.[a-z0-9-]{1,63}\.[a-f0-9]{48}|[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev\b|"
                          rb"Bearer [a-f0-9]{64}|-----BEGIN [A-Z ]*PRIVATE KEY-----\s+[A-Za-z0-9+/=]{32}", data)):
            raise SystemExit(f"Possible credential or local path in {path.name}. Refusing deployment.")
    print("Checked allowlist, firmware hashes, personal paths and credentials.")


def verify(site, base):
    def get(route):
        request = Request(base + route, headers={
            "Accept-Encoding": "identity",
            "User-Agent": "Muse-Gadget-Preview-Check/1.0 (+https://github.com/paulobrien/muse-gadget)",
        })
        for attempt in range(3):
            try:
                with urlopen(request, timeout=45) as response:
                    return response.read(), response.headers
            except HTTPError as error:
                if error.code < 500 or attempt == 2:
                    raise
            except (OSError, IncompleteRead):
                if attempt == 2:
                    raise
            print("Retrying hosted check", route or "/", flush=True)
            time.sleep(2 ** attempt)

    for path in sorted(site.iterdir()):
        if path.name == "_headers":
            continue
        route = "" if path.name == "index.html" else path.name
        data, headers = get(route)
        if data != path.read_bytes():
            raise SystemExit("Hosted file differs: " + path.name)
        if headers.get("Permissions-Policy") != "serial=(self)" or "no-store" not in headers.get("Cache-Control", ""):
            raise SystemExit("Missing response policy on " + path.name)
        expected = {"index.html": MAIN_CSP, "redeem.js": INVITE_CSP}.get(path.name)
        if expected and headers.get("Content-Security-Policy") != expected:
            raise SystemExit("Wrong content security policy on " + path.name)
    for path in [".git/config", "worker.json", "manifest.json", "profiles.json", ".stage/profiles.json", "_headers"]:
        try:
            get(path)
            raise SystemExit("Unexpected route: " + path)
        except HTTPError as error:
            if error.code != 404:
                raise
    print("All hosted bytes, headers and missing routes verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    check(STAGE / "site", json.loads((STAGE / "profiles.json").read_text()))
    if args.verify:
        verify(STAGE / "site", BASE)
