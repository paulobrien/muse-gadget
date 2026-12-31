"""Check and package a local Wi-Fi test build without opening a serial port."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile

from flash_muse import FLASH_MB, PARTITION_SHA256, REGIONS, verify_conversation, verify_layout

ROOT = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_image(data, flash_mb, application):
    # The SDK's app signature occupies one 4 KiB sector.
    # Check the ordinary ESP image digest. This does not establish release trust.
    if application:
        if data[-4096:-4094] != b"\xe7\x02":
            raise SystemExit("Missing SDK signature sector.")
        data = data[:-4096]
    if (len(data) < 112 or data[0] != 0xE9 or data[12:14] != b"\x09\x00"
            or data[3] >> 4 != {16: 4, 32: 5}[flash_mb] or data[23] != 1
            or hashlib.sha256(data[:-32]).digest() != data[-32:]):
        raise SystemExit("ESP32-S3 image header, flash size or digest mismatch.")


def check_termination_profile(board, config, *, requested, signed, wake_word):
    enabled = "CONFIG_MUSE_ROUND_TERMINATION_25MA=y" in config
    if enabled != requested:
        raise SystemExit("Unexpected charger profile excluded from installer packages.")
    if enabled and (board != "s3-175c" or not signed or not wake_word or
                    "CONFIG_MUSE_CHARGE_DARK=y" not in config or
                    "CONFIG_MUSE_COMMUNITY_OTA=y" not in config):
        raise SystemExit("25 mA termination requires the signed 1.75C wake build with early PMU checks.")


def payload(board, build, revision, *, signed_app=None, wake_word=False, round_termination_25=False):
    config = (build / "sdkconfig").read_text(encoding="utf-8").splitlines()
    check_termination_profile(board, config, requested=round_termination_25,
                              signed=signed_app is not None, wake_word=wake_word)
    verify_conversation(config, wake_word=wake_word)
    if wake_word and (signed_app is None or "CONFIG_MUSE_WAKEWORD_STARTS_CALL=y" not in config):
        raise SystemExit("Expected a signed build supporting the optional wake action.")
    verify_layout(build, config, board)
    files = {name: (build / name).read_bytes() for name, _ in REGIONS.values()}
    if digest(files["partition_table/partition-table.bin"]) != PARTITION_SHA256:
        raise SystemExit("Unexpected partition table.")
    if files["ota_data_initial.bin"] != b"\xff" * 8192:
        raise SystemExit("Expected empty OTA selection data.")
    if signed_app is not None:
        if ("CONFIG_MUSE_COMMUNITY_OTA=y" not in config or len(signed_app) > 0x400000
                or signed_app[:-4096] != files["muse-gadget.bin"]):
            raise SystemExit("Signed app does not match this release build.")
        files["muse-gadget.bin"] = signed_app
    app = files["muse-gadget.bin"]
    check_image(app, FLASH_MB[board], True)
    check_image(files["bootloader/bootloader.bin"], FLASH_MB[board], False)
    version = app[48:80].split(b"\0")[0].decode("ascii")
    if not version.endswith("+g" + revision[:8]) or app[80:92] != b"muse-gadget\0":
        raise SystemExit(f"Rebuild {board} from the clean pinned SDK before packaging.")
    # Generate from validated constants, never copy arbitrary CLI options.
    args = "--flash-mode dio --flash-freq 80m --flash-size keep\n"
    args += "".join(f"{offset:#x} {name}\n" for offset, (name, _) in REGIONS.items())
    if (build / "flash_args").read_text().split() != args.split():
        raise SystemExit("Unexpected flash arguments.")
    files["flash_args"] = args.encode()
    manifest = dict(board=board, flash_mb=FLASH_MB[board], version=version, sdk=revision,
                    profile="wifi-conversation", channel="local-test",
                    parts=[dict(offset=offset, path=name, size=len(files[name]),
                                sha256=digest(files[name])) for offset, (name, _) in REGIONS.items()])
    if round_termination_25:
        manifest["guardedTerminationMa"] = 25
    files["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    files["README.txt"] = (
        f"Waveshare {board} only, {FLASH_MB[board]} MiB flash. Wi-Fi conversation {version}.\n"
        "Development build. Verify the exact board, revision and flash capacity first.\n"
        "USB identifiers cannot distinguish these models. Back up the entire flash privately.\n"
        "The included flash_args writes bootloader, partition table, empty OTA selection and app.\n"
        "It resets the active slot. Use only for a reviewed USB install. No public OTA support.\n"
        "Never install on a different board or a device requiring a different signing key.\n"
    ).encode()
    files["SHA256SUMS.txt"] = "".join(f"{digest(d)}  {p}\n" for p, d in files.items()).encode()
    return files


def package(board, files, output):
    output.mkdir(parents=True, exist_ok=True)
    tag = digest(files["muse-gadget.bin"])[:8]
    path = output / f"muse-{board}-wifi-conversation-{tag}.zip"
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    with ZipFile(path) as archive:
        if sorted(archive.namelist()) != sorted(files) or any(
                archive.read(k) != v for k, v in files.items()):
            raise SystemExit("Archive verification failed.")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", choices=FLASH_MB)
    args = parser.parse_args()
    git = ["git", "-C", str(ROOT / "sdk")]
    if subprocess.check_output(git + ["status", "--porcelain"]):
        raise SystemExit("Commit the SDK changes and rebuild before packaging.")
    revision = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
    build = Path.home() / "esp" / f"b{args.board[3:]}exp"
    files = payload(args.board, build, revision)
    path = package(args.board, files, ROOT / "firmware")
    print(f"{path.name}  {len(files['muse-gadget.bin'])} app bytes  SHA256 {digest(path.read_bytes())}")
