"""Check local Wi-Fi + wake builds together before signing. No USB access."""
import hashlib
from pathlib import Path
import subprocess

from flash_muse import PARTITION_SHA256, verify_conversation, verify_layout


SDK = Path(__file__).resolve().parent / "sdk"
TARGETS = {"s3-18": "build-pub", "s3-175c": "build-pc"}
IDENTITY = {"CONFIG_MUSE_" + key for key in (
    "BOARD_ID", "BOARD_WAVESHARE_S3_18", "BOARD_WAVESHARE_S3_175C",
    "DEVICE_MODEL_ID", "DEVICE_MODEL_NAME", "DEVICE_GUIDE",
)}


def shared_settings(lines):
    settings = {}
    for line in lines:
        key, _, value = line.partition("=")
        if key.startswith(("CONFIG_MUSE_", "CONFIG_LV_", "CONFIG_SPIRAM_")) and key not in IDENTITY:
            settings[key] = value
    return settings


def compare(left, right):
    changed = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
    if changed:
        # Never include configuration values in reports.
        raise SystemExit("Different settings for " + ", ".join(changed))


def main():
    revision = subprocess.check_output(["git", "-C", str(SDK), "rev-parse", "HEAD"], text=True).strip()[:8]
    profiles = []
    versions = set()
    for board, directory in TARGETS.items():
        build = SDK / "esp32" / directory
        lines = (build / "sdkconfig").read_text(encoding="utf8").splitlines()
        verify_conversation(lines, wake_word=True)
        verify_layout(build, lines, board)
        for feature in ("LATEST_REPLY", "MOTION_GESTURES", "SCREEN_ROTATION", "WAKEWORD_STARTS_CALL"):
            if f"CONFIG_MUSE_{feature}=y" not in lines:
                raise SystemExit(f"{board} missing {feature}")
        profiles.append(shared_settings(lines))
        table = (build / "partition_table/partition-table.bin").read_bytes()
        if hashlib.sha256(table).hexdigest() != PARTITION_SHA256:
            raise SystemExit(f"{board} partition map changed")
        app = (build / "muse-gadget.bin").read_bytes()
        version = app[48:80].partition(b"\0")[0].decode("ascii")
        if not version.endswith("+g" + revision):
            raise SystemExit(f"{board} needs rebuilding at {revision}")
        versions.add(version)
        space = 0x400000 - len(app) - 4096
        if space < 0:
            raise SystemExit(f"{board} has no room for its signature")
        print(f"{board} {version}  {space:,} bytes spare after reserving a signature sector")
    if len(versions) != 1:
        raise SystemExit("Firmware versions differ")
    compare(*profiles)
    print(f"{len(profiles[0])} shared Muse, LVGL and PSRAM settings match")


if __name__ == "__main__":
    main()
