"""No real keys, firmware, network access or hardware required."""
import hashlib
import io
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives import serialization as ser
from signing import header

VERSION = "1.1.1+g12345678"


def image(board):
    app = bytearray(4096)
    app[0], app[3], app[12], app[23] = 0xe9, 64 if board == "s3-18" else 80, 9, 1
    app[48:48+len(VERSION)] = VERSION.encode()
    app[80:92] = b"muse-gadget\0"
    model = f"muse-gadget-waveshare-{board}".encode()
    app[400:400+len(model)] = model
    app[288:352] = struct.pack("<4sBBH16s32s8s", b"MGBD", 1, 4, 9, b"",
                                release.board_id(board).encode(), hashlib.sha256(model).digest()[:8])
    app[-32:] = hashlib.sha256(app[:-32]).digest()
    return bytes(app)


class Releases(TestCase):
    def test_square_voice_profile_is_explicit_and_excludes_ble_updater(self):
        signer = ec.generate_private_key(ec.SECP256R1())
        for board in release.BUILDS:
            for flags in (4, 5, 7):
                data = bytearray(image(board))
                data[293] = flags
                data[-32:] = hashlib.sha256(data[:-32]).digest()
                for enabled in (False, True):
                    with self.subTest(board=board, flags=flags, enabled=enabled):
                        allowed = (board == 's3-18' and flags == 5) if enabled else flags == 4
                        if allowed:
                            feed = release.manifest(board, VERSION, bytes(data), signer, bluetooth_voice=enabled)
                            release.verify_feed(board, VERSION, bytes(data), feed, signer.public_key(),
                                                bluetooth_voice=enabled)
                        else:
                            with self.assertRaises(ValueError):
                                release.identity(data, board, VERSION, bluetooth_voice=enabled)
        with self.assertRaises(ValueError):
            release.sign('s3-175c', '1.5.0', wake_word=True, bluetooth_voice=True)
        with self.assertRaises(ValueError):
            release.sign('s3-18', '1.5.0', bluetooth_voice=True)

    def test_termination_profile_scope(self):
        import tempfile
        from package_firmware import payload

        with self.assertRaisesRegex(ValueError, "Wrong board"):
            release.sign("s3-18", "1.4.1", wake_word=True, round_termination_25=True)
        with self.assertRaisesRegex(ValueError, "Wrong board"):
            release.sign("s3-175c", "1.4.1", round_termination_25=True)
        with tempfile.TemporaryDirectory() as folder:
            build = Path(folder)
            (build / "sdkconfig").write_text("CONFIG_MUSE_ROUND_TERMINATION_25MA=y\n")
            with self.assertRaisesRegex(SystemExit, "excluded from installer"):
                payload("s3-175c", build, "0" * 40, wake_word=True)

    def test_guarded_termination_packaging(self):
        from package_firmware import check_termination_profile
        cfg = {"CONFIG_MUSE_ROUND_TERMINATION_25MA=y", "CONFIG_MUSE_CHARGE_DARK=y",
               "CONFIG_MUSE_COMMUNITY_OTA=y"}
        args = dict(board="s3-175c", config=cfg, requested=True, signed=True, wake_word=True)
        check_termination_profile(**args)
        for override in [dict(board="s3-18"), dict(board="s3-175"), dict(requested=False),
                         dict(signed=False), dict(wake_word=False), *(dict(config=cfg-{key}) for key in cfg)]:
            with self.subTest(override=override), self.assertRaises(SystemExit):
                check_termination_profile(**(args | override))

    def test_signed_manifest(self):
        signer = ec.generate_private_key(ec.SECP256R1())
        for board in release.BUILDS:
            data = image(board)
            feed = release.manifest(board, VERSION, data, signer)
            def verify(app=data, msg=feed, key=signer.public_key()):
                release.verify_feed(board, VERSION, app, msg, key)
            verify()
            with self.assertRaises(InvalidSignature):
                verify(key=ec.generate_private_key(ec.SECP256R1()).public_key())
            with self.assertRaises(InvalidSignature):
                verify(msg=feed[:-1] + bytes([feed[-1]^1]))
            for msg in (feed[:-1], feed+b"x", feed.replace(b"preview", b"another")):
                with self.assertRaises(ValueError):
                    verify(msg=msg)
            for app in (data[:-1], data+b"x"*4096, data.replace(b"MGBD", b"xxxx"),
                        data[:344]+bytes(8)+data[352:], data[:-1]+bytes([data[-1]^1])):
                with self.assertRaises(ValueError):
                    verify(app=app)

    def test_board_and_version(self):
        with self.assertRaises(ValueError):
            release.body("s3-175c", VERSION, image("s3-18"))
        with self.assertRaises(ValueError):
            release.body("s3-175", VERSION, image("s3-175c"))
        with self.assertRaises(ValueError):
            release.body("s3-18", "01.1.1+g12345678", image("s3-18"))

    def test_esp_signature_sector(self):
        app = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        feed = ec.generate_private_key(ec.SECP256R1())
        with TemporaryDirectory() as d:
            public = Path(d)/"keys.h"
            public.write_text(header(app, feed))
            raw, signed = Path(d)/"test.bin", Path(d)/"signed.bin"
            raw.write_bytes(image("s3-18"))
            pem = io.BytesIO(app.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()))
            with raw.open("rb") as src:
                release.espsecure.sign_secure_boot_v2([pem], str(signed), False, False, None, [], [], src)
            data = signed.read_bytes()
            with self.assertRaises(ValueError):
                release.verify_app(data, "s3-18")
            with patch.object(release, "PUBLIC", public):
                msg = release.manifest("s3-18", VERSION, data, feed)
                release.validate_release("s3-18", VERSION, data, msg)
                corrupt = bytearray(data)
                corrupt[-3000] ^= 1
                with self.assertRaises(release.espsecure.esptool.FatalError):
                    release.verify_app(bytes(corrupt), "s3-18")


if __name__ == "__main__":
    main()
