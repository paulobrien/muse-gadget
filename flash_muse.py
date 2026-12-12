"""Write only the SDK flash_args regions on the known, backed-up S3 board."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys

from muse_usb import device_settings, monitor, port_name

BUILD = Path.home() / "esp/b18"
LIVE = Path.home() / "esp/b18live"
EXPERIMENTAL = Path.home() / "esp/b18exp"
BASELINE = Path(__file__).resolve().parent / "baseline-6a1630e3"
# Shared stock partition layout, independent of the device's private flash dump.
PARTITION_SHA256 = "4294c3a9a4ee2882eeb99ef3a01bed674130eb8fdacac390ef4c5e4576a3afe7"


def preflight(build=BUILD):
    usb_serial, digest = device_settings()
    backup = Path.home() / "AppData/Local/MuseGadget/Backups" / (usb_serial[-6:].lower() + "-original")
    original = backup / "original.bin"
    if not original.is_file() or original.stat().st_size != 0x1000000 or hashlib.sha256(original.read_bytes()).hexdigest() != digest:
        raise SystemExit("Original backup missing or damaged. No flash.")
    config = (build / "sdkconfig").read_text(encoding="utf-8").splitlines()
    if build in (LIVE, EXPERIMENTAL):
        settings = (Path(__file__).with_name("sdkconfig.live-voice")).read_text().splitlines()
        if build == EXPERIMENTAL:
            settings += (Path(__file__).with_name("sdkconfig.avatars")).read_text().splitlines()
        if not all(line in config for line in settings if line):
            raise SystemExit("Configuration does not match the requested profile.")
        table = (build / "partition_table/partition-table.bin").read_bytes()
        saved = BASELINE / "partition_table/partition-table.bin"
        if hashlib.sha256(table).hexdigest() != PARTITION_SHA256 or (saved.exists() and table != saved.read_bytes()):
            raise SystemExit("This build would change the original Muse partition layout.")
    elif "CONFIG_MUSE_REALTIME_VOICE=y" in config:
        raise SystemExit("Unexpected live calls in a standard build.")
    if build == BASELINE:
        for line in (BASELINE / "SHA256SUMS.txt").read_text().splitlines():
            digest, file = line.split(maxsplit=1)
            if hashlib.sha256((BASELINE / file).read_bytes()).hexdigest() != digest.lower():
                raise SystemExit("Saved baseline checksum mismatch: " + file)
    for setting in ('IDF_TARGET="esp32s3"', 'ESPTOOLPY_FLASHSIZE="16MB"',
                    'MUSE_BOARD_WAVESHARE_S3_18=y', 'MUSE_ENABLED=y', 'SPIRAM_MODE_OCT=y',
                    'PARTITION_TABLE_CUSTOM_FILENAME="partitions_muse.csv"'):
        if "CONFIG_" + setting not in config:
            raise SystemExit("Wrong build configuration: " + setting)
    for setting in ("SECURE_BOOT", "SECURE_FLASH_ENC_ENABLED", "HOMEHUB_PAIRING_EFUSE_AUTH",
                    "MUSE_GADGET_AUTOMATION", "MUSE_POWER_TEST"):
        if "CONFIG_" + setting + "=y" in config:
            raise SystemExit("Unexpected configuration: " + setting)
    if any(re.match(r'CONFIG_GADGET_SDK_TOKEN="[^"]+', line) for line in config):
        raise SystemExit("Embedded token detected. Use the USB setup instead.")
    lines = (build / "flash_args").read_text().strip().splitlines()
    if "--erase-all" in lines[0] or "--force" in lines[0]:
        raise SystemExit("Unsafe flash options")
    regions = {0: ("bootloader/bootloader.bin", 0x10000),
               0x10000: ("partition_table/partition-table.bin", 0x1000),
               0x1D000: ("ota_data_initial.bin", 0x2000),
               0x20000: ("muse-gadget.bin", 0x400000)}
    for line in lines[1:]:
        offset, filename = line.split()
        expected, limit = regions.pop(int(offset, 0))
        if filename.replace("\\", "/") != expected or not 0 < (build / expected).stat().st_size <= limit:
            raise SystemExit("Unexpected flash layout. No flash.")
    if regions:
        raise SystemExit("Incomplete flash layout. No flash.")
    return len(lines) - 1


def flash(build=BUILD):
    count = preflight(build)
    port = port_name()
    cmd = [sys.executable, "-m", "esptool", "--chip", "esp32s3", "-p", port, "-b", "460800"]
    print(f"Backup verified. Writing {count} regions on {port}. Leave USB connected.", flush=True)
    result = subprocess.run(cmd + ["--before", "default-reset", "--after", "no-reset",
                                   "write-flash", "@flash_args"], cwd=build,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = (build if build != BASELINE else BASELINE.parent) / "muse_flash.log"
    log.write_bytes(result.stdout)
    verified = result.stdout.count(b"Hash of data verified")
    print(f"{verified}/{count} regions verified.", flush=True)
    if result.returncode or verified != count:
        raise SystemExit("No reset requested. Leave board connected and inspect muse_flash.log.")
    for before in ("no-reset", "default-reset"):
        rc = subprocess.run(cmd + ["--before", before, "--after", "watchdog-reset", "read-mac"],
                            cwd=build, stdout=subprocess.DEVNULL).returncode
        if not rc:
            break
    else:
        raise SystemExit("Flash verified. Automatic reset failed.")
    monitor(35, port)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    choices = parser.add_mutually_exclusive_group()
    choices.add_argument("--live-voice", action="store_true", help="Install experimental Wi-Fi calls")
    choices.add_argument("--experimental", action="store_true", help="Install live calls and all four avatar options")
    choices.add_argument("--baseline", action="store_true", help="Restore the saved standard Muse firmware")
    parser.add_argument("--check", action="store_true", help="Verify files only, without touching USB")
    args = parser.parse_args()
    selected = EXPERIMENTAL if args.experimental else LIVE if args.live_voice else BASELINE if args.baseline else BUILD
    if args.check:
        print(f"{preflight(selected)} regions checked in {selected}")
    else:
        flash(selected)
