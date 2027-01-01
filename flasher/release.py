"""Sign only verified community builds. Public installers and OTA share the same app bytes."""
import argparse
import hashlib
import io
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

import espsecure
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, rsa, utils

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from flash_muse import PARTITION_SHA256, FLASH_MB, verify_conversation, verify_layout
from package_firmware import check_image
from signing import keys, PUBLIC

BUILDS = {"s3-18": "build-pub", "s3-175c": "build-pc"}
VERSION = r"(?:0|[1-9]\d{0,2})(?:\.(?:0|[1-9]\d{0,2})){2}\+g[a-f0-9]{8}"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def board_id(board):
    require(board in BUILDS, "Unsupported release board")
    return "waveshare_" + board.replace("-", "_")


def identity(data, board, version, *, bluetooth_voice=False):
    require(re.fullmatch(VERSION, version), "Unexpected version")
    require(not bluetooth_voice or board in ("s3-18", "s3-175c"), "Unsupported Bluetooth voice board")
    require(data[48:80] == version.encode().ljust(32, b"\0") and data[80:92] == b"muse-gadget\0",
            "Unexpected firmware version or project")
    name = board_id(board).encode()
    model = f"muse-gadget-waveshare-{board}".encode()
    flags = 5 if bluetooth_voice else 4  # Model, optionally gadget audio. Never SMP.
    desc = struct.pack("<4sBBH16s32s8s", b"MGBD", 1, flags, 9, b"", name, hashlib.sha256(model).digest()[:8])
    require(data[288:352] == desc and model+b"\0" in data, "Incorrect or missing board, profile or model")
    require(data[3] >> 4 == {16: 4, 32: 5}[FLASH_MB[board]], "Wrong capacity")


def body(board, version, app, *, bluetooth_voice=False):
    identity(app, board, version, bluetooth_voice=bluetooth_voice)
    require(0 < len(app) <= 0x400000 and len(app) % 4096 == 0, "File size outside slot")
    prefix = f"muse-ota-v1|preview|wifi-conversation|{board_id(board)}|{PARTITION_SHA256}|"
    return prefix.encode() + struct.pack("<32sI32s", version.encode(), len(app), hashlib.sha256(app).digest())


def manifest(board, version, app, signer, *, bluetooth_voice=False):
    msg = body(board, version, app, bluetooth_voice=bluetooth_voice)
    r, s = utils.decode_dss_signature(signer.sign(msg, ec.ECDSA(hashes.SHA256())))
    return msg + r.to_bytes(32, "big") + s.to_bytes(32, "big")


def verify_feed(board, version, app, feed, public, *, bluetooth_voice=False):
    require(feed[:-64] == body(board, version, app, bluetooth_voice=bluetooth_voice), "Manifest differs from signed image")
    sig = utils.encode_dss_signature(int.from_bytes(feed[-64:-32], "big"), int.from_bytes(feed[-32:], "big"))
    public.verify(sig, feed[:-64], ec.ECDSA(hashes.SHA256()))


def public_keys():
    root = PUBLIC.read_text(encoding="ascii")
    fingerprint = re.search(r"SHA-256 ([0-9a-f]{64})", root)[1]
    point = bytes(int(x, 16) for x in re.findall(r"0x([0-9a-f]{2})", root))
    return fingerprint, ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), point)


def verify_app(data, board):
    check_image(data, FLASH_MB[board], True)
    block = data[-4096:]
    require(block[1216:] == b"\xff" * (4096-1216), "Unexpected additional signatures")
    # ESP Secure Boot V2 RSA block. Pin the SPKI of the embedded public key,
    # then ask Espressif's verifier to validate the image against that key.
    n = int.from_bytes(block[36:420], "little")
    e = int.from_bytes(block[420:424], "little")
    pub = ser.PublicFormat.SubjectPublicKeyInfo
    key = rsa.RSAPublicNumbers(e, n).public_key()
    require(hashlib.sha256(key.public_bytes(ser.Encoding.DER, pub)).hexdigest() == public_keys()[0],
            "App signing identity mismatch")
    pem = io.BytesIO(key.public_bytes(ser.Encoding.PEM, pub))
    espsecure.verify_signature_v2(False, None, pem, io.BytesIO(data))


def validate_release(board, version, data, feed, *, bluetooth_voice=False):
    verify_feed(board, version, data, feed, public_keys()[1], bluetooth_voice=bluetooth_voice)
    verify_app(data, board)


def sign(board, release, *, wake_word=False, round_termination_25=False, bluetooth_voice=False):
    require(board in BUILDS, "Unsupported board")
    if round_termination_25:
        require(board == "s3-175c" and wake_word, "Wrong board or profile for guarded termination")
    build = ROOT / "sdk/esp32" / ("build-iterm" if round_termination_25 else BUILDS[board])
    if bluetooth_voice:
        require(board in ("s3-18", "s3-175c") and wake_word, "Bluetooth voice needs the AMOLED wake build")
        build = ROOT / "sdk/esp32" / ("build-bt175c" if board == "s3-175c" else "build-bt18")
    git = ["git", "-C", str(ROOT / "sdk")]
    require(not subprocess.check_output(git+["status", "--porcelain"]), "Dirty SDK")
    revision = subprocess.check_output(git+["rev-parse", "HEAD"], text=True).strip()
    version = release + "+g" + revision[:8]
    config = (build/"sdkconfig").read_text().splitlines()
    require(("CONFIG_MUSE_ROUND_TERMINATION_25MA=y" in config) == round_termination_25,
            "Unexpected charge termination configuration")
    if round_termination_25:
        require("CONFIG_MUSE_CHARGE_DARK=y" in config, "Missing early PMU initialization")
    verify_conversation(config, wake_word=wake_word, bluetooth_voice=bluetooth_voice)
    verify_layout(build, config, board)
    require({"CONFIG_MUSE_COMMUNITY_OTA=y", "CONFIG_SECURE_SIGNED_ON_UPDATE_NO_SECURE_BOOT=y",
             "CONFIG_SECURE_SIGNED_APPS_RSA_SCHEME=y", "# CONFIG_SECURE_BOOT_BUILD_SIGNED_BINARIES is not set"
             }.issubset(config), "Wrong release signing configuration")
    table = (build/"partition_table/partition-table.bin").read_bytes()
    require(hashlib.sha256(table).hexdigest() == PARTITION_SHA256, "Partition mismatch")
    unsigned = (build/"muse-gadget.bin").read_bytes()
    identity(unsigned, board, version, bluetooth_voice=bluetooth_voice)
    check_image(unsigned, FLASH_MB[board], False)
    require(len(unsigned) % 4096 == 0 and len(unsigned) < 0x400000, "Unsigned app size")
    require(b"https://muse-gadget-flasher.pages.dev/" + board.encode() + b".ota\0" in unsigned,
            "Release URL missing")
    point = public_keys()[1].public_bytes(ser.Encoding.X962, ser.PublicFormat.UncompressedPoint)
    require(point in unsigned, "Wrong feed key")
    require(not re.search(rb"(?i)[a-z]:[\\/]+users[\\/]|mgst_[a-z0-9_-]{43}|[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev\b",
                          unsigned), "Private data in app")
    dest = build/"community.bin"
    feed_file = build/"community.ota"
    if dest.exists() and dest.read_bytes()[:-4096] == unsigned and feed_file.exists():
        validate_release(board, version, dest.read_bytes(), feed_file.read_bytes(), bluetooth_voice=bluetooth_voice)
        print("Reusing verified signature", board, version)
        return
    private, signer = keys()
    with tempfile.TemporaryDirectory(dir=build) as temp:
        path = Path(temp)/"app.bin"
        pem = io.BytesIO(private.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()))
        with (build/"muse-gadget.bin").open("rb") as src:
            espsecure.sign_secure_boot_v2([pem], str(path), False, False, None, [], [], src)
        data = path.read_bytes()
        require(data[:-4096] == unsigned, "Build changed while signing")
        feed = manifest(board, version, data, signer, bluetooth_voice=bluetooth_voice)
        validate_release(board, version, data, feed, bluetooth_voice=bluetooth_voice)
        path.replace(dest)
        feed_file.write_bytes(feed)
    print("Verified", board, version, hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", choices=BUILDS)
    parser.add_argument("release")
    parser.add_argument('--wake-word', action='store_true', help='Expect the opt-in Hey Muse and long Voice Notes build')
    parser.add_argument('--round-termination-25', action='store_true', help='Sign the guarded 1.75C charge cutoff build')
    parser.add_argument('--bluetooth-voice', action='store_true', help='Sign the AMOLED Wi-Fi-first build')
    args = parser.parse_args()
    sign(args.board, args.release, wake_word=args.wake_word, round_termination_25=args.round_termination_25,
         bluetooth_voice=args.bluetooth_voice)
