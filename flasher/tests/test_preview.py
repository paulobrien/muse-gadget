"""The Pages upload gate must fail closed, independently of the ESP-IDF build."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from preview import HEADERS, check
import pocket


class PreviewTest(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.site = Path(temp.name)
        home = patch.object(Path, "home", return_value=self.site)
        home.start()
        self.addCleanup(home.stop)
        for name in ("index.html", "installer.js", "redeem.js", "device.svg", "style.css", "pds.css", "theme.js", "screen-home.png", "notices.txt", "404.html"):
            (self.site / name).write_bytes(b"static")
        (self.site / "_headers").write_text(HEADERS)
        parts = []
        for offset in (0, 0x10000, 0x1d000, 0x20000):
            data = offset.to_bytes(4, "little")
            digest = sha256(data).hexdigest()
            name = digest + ".bin"
            parts.append(dict(path=name, offset=offset, size=len(data), sha256=digest))
            (self.site / name).write_bytes(data)
        verifier = patch("release.validate_release")
        self.verifier = verifier.start()
        self.addCleanup(verifier.stop)
        for board in ("s3-18", "s3-175c"):
            (self.site / (board + ".ota")).write_bytes(b"feed")
        self.manifest = dict(channel="community-preview", board="s3-18", profile="wifi-conversation", version="test",
                             flash_mb=16, parts=parts)
        self.profiles = {"s3-18": self.manifest, "s3-175c": dict(self.manifest, board="s3-175c", flash_mb=32)}
        app = bytearray(100)
        app[48:52] = b"test"
        app.extend(b"muse-gadget-pocket-dongle-s3")
        name = sha256(app).hexdigest()
        (self.site / (name + ".bin")).write_bytes(app)
        pin = patch("pocket.PROFILE", dict(pocket.PROFILE, version="test",
                    parts=[dict(path=name + ".bin", size=len(app), sha256=name)]))
        self.profiles[pocket.BOARD] = pin.start()
        self.addCleanup(pin.stop)
        check(self.site, self.profiles)
        self.assertEqual(self.verifier.call_count, 2)

    def test_dongle_profile_is_required_and_pinned(self):
        self.profiles[pocket.BOARD] = dict(pocket.PROFILE, version="other")
        with self.assertRaises(SystemExit):
            check(self.site, self.profiles)
        del self.profiles[pocket.BOARD]
        with self.assertRaises(SystemExit):
            check(self.site, self.profiles)

    def test_charger_notice_must_match_board_and_firmware(self):
        for board in ("s3-18", "s3-175c"):
            self.profiles[board]["guardedTerminationMa"] = 25
            with self.assertRaisesRegex(SystemExit, "[Cc]harger profile"):
                check(self.site, self.profiles)
            del self.profiles[board]["guardedTerminationMa"]

    def test_invalid_release_blocks_site(self):
        self.verifier.side_effect = ValueError("Invalid signature")
        with self.assertRaises(ValueError):
            check(self.site, self.profiles)

    def test_round_size_must_match(self):
        self.profiles["s3-175c"]["flash_mb"] = 16
        with self.assertRaises(SystemExit):
            check(self.site, self.profiles)

    def test_reject_private_data(self):
        for value in (b"C:/Users/test/source", b"C:\\Users\\test", b"/home/test/build",
                      b"mgst_" + b"A" * 43, b"M1.example." + b"1" * 48,
                      b"app.example.workers.dev", b"-----BEGIN PRIVATE KEY-----\n" + b"A" * 48):
            with self.subTest(value=value), self.assertRaises(SystemExit):
                (self.site / "installer.js").write_bytes(value)
                check(self.site, self.profiles)

    def test_reject_extra_file(self):
        (self.site / "backup.bin").write_bytes(b"")
        with self.assertRaises(SystemExit):
            check(self.site, self.profiles)

    def test_reject_replaced_image(self):
        (self.site / self.manifest["parts"][0]["path"]).write_bytes(b"oops")
        with self.assertRaises(SystemExit):
            check(self.site, self.profiles)

    def test_reject_local_build(self):
        self.manifest["channel"] = "local-test"
        with self.assertRaises(SystemExit):
            check(self.site, self.profiles)


if __name__ == "__main__":
    main()
