"""Provision or inspect the on-device animation updater over the paired board's USB port."""
import argparse
import json
from pathlib import Path
import re
import time

from avatar_status import query
from muse_usb import connect, port_name

PRIVATE = Path.home() / "AppData" / "Local" / "MuseGadget" / "AnimationSync"


def setup_command():
    try:
        host = (PRIVATE / "host.txt").read_text(encoding="ascii").strip()
        key = json.loads((PRIVATE / "worker.json").read_text(encoding="utf-8-sig"))["DEVICE_KEY"]
        if (re.fullmatch(r"muse-avatar-sync\.[a-z0-9-]{1,63}\.workers\.dev", host)
                and isinstance(key, str) and re.fullmatch(r"[a-f0-9]{64}", key)):
            return f"avatar.cloud.set={host} {key}".encode("ascii")
    except (OSError, KeyError, ValueError, TypeError):
        pass
    raise SystemExit("Missing or invalid local animation service settings.")


def command(port, word=b"avatar.cloud"):
    # Never echo the outbound command or unfiltered serial data, even on timeout.
    port.write(b"\n>" + word + b"\n")
    end = time.monotonic() + 7
    while time.monotonic() < end:
        line = port.read_until(size=4096)
        if b"@avatar_cloud " not in line:
            continue
        try:
            data = json.loads(line.partition(b"@avatar_cloud ")[2])
            state = data["state"]
            if not re.fullmatch("[a-z]{2,16}", state):
                continue
            values = [int(data[k]) for k in ("http", "received", "installed")]
        except (ValueError, TypeError, KeyError):
            continue
        print(f"{state}   HTTP {values[0]}   clip {values[1]} B   pack {values[2]} B", flush=True)
        if state == "rejected":
            raise SystemExit("The device rejected setup. Check pairing and the personal avatar.")
        return state
    raise SystemExit("Updater unavailable. Check the firmware version and USB connection.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("setup", "status", "sync", "off", "watch"))
    args = parser.parse_args()
    with connect(port_name()) as port:
        dev = query(port, b"status", b"@status ")["device"]
        state = command(port)
        if args.action in ("status", "off"):
            if args.action == "off":
                command(port, b"avatar.cloud.off")
            return
        if args.action in ("setup", "sync"):
            if dev["link"]["paired"] is not True:
                raise SystemExit("Pair the board first.")
            port.write(b"w")
            state = command(port, setup_command() if args.action == "setup" else b"avatar.cloud.sync")
        end = time.monotonic() + 900  # Allow for six sequential transfers and conversions.
        while state not in ("current", "installed"):
            if state in ("off", "retry", "paused") or time.monotonic() >= end:
                raise SystemExit("No install confirmed. Enabled boards retry automatically when idle.")
            time.sleep(3)
            state = command(port)
        query(port, b"avatar.motion", b"@avatar_motion ")


if __name__ == "__main__":
    main()
