"""Check this gadget's avatar options without printing account or image data."""
import argparse
import json
import re
import time

from muse_usb import connect, port_name, status_line


def query(s, word, prefix, timeout=6):
    s.write(b"\n>" + word + b"\n")
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        line = s.read_until(size=4096)
        if b"@avatar_export_error " in line:
            raise SystemExit("Avatar asset list unavailable")
        if prefix not in line:
            continue
        try:
            data = json.loads(line.partition(prefix)[2])
        except ValueError:
            continue
        if word == b"status":
            if not status_line(line):
                continue
        else:
            keys = ("source", "status", "width", "height", "alpha", "cache_writes", "cache_loads",
                    "enabled", "matching", "running", "failed", "coverage", "errors", "pack_bytes",
                    "clip", "call_fps", "call_frames", "decoded_frames", "ui_frames", "installs", "identity_reads", "file_reads",
                    "downloaded_bytes", "completed_refreshes", "peak_bytes", "refresh_ms")
            result = {k: data[k] for k in keys if isinstance(data.get(k), (bool, int))}
            if word != b"avatar.assets":
                for k in ("source", "status"):
                    if re.fullmatch(r"[A-Za-z ()-]{1,36}", str(data.get(k, ""))):
                        result[k] = data[k]
            if word == b"avatar.motion" and type(result.get("coverage")) is int:
                names = ("idle", "waking", "working", "making_something",
                         "waiting_for_subagents", "milestone_level_up")
                result["clips"] = [name for i, name in enumerate(names) if result["coverage"] & (1 << i)]
            print(word.decode(), result, flush=True)
        return data
    raise SystemExit("No response to " + word.decode())


def inspect(source, assets, style):
    with connect(port_name()) as s:
        d = query(s, b"status", b"@status ")["device"]
        print("Paired:", d["link"]["paired"] is True, "Online:", d["link"]["state"] == "Online")
        a = query(s, b"avatar", b"@avatar ")
        if source or style or assets:
            s.write(b"w")
        if source and a["source"] != source:
            s.write(b"\n>avatar.source=" + source.encode() + b"\n")
        elif source == "personal" and not a["width"]:
            s.write(b"\n>avatar.refresh\n")
        if source:
            for _ in range(16):
                time.sleep(2)
                a = query(s, b"avatar", b"@avatar ")
                if a["source"] == source and (source == "builtin" or a["width"] > 0):
                    break
        if style:
            s.write(b"\n>pixel." + (b"on" if style == "pixel" else b"off") + b"\n")
            time.sleep(1)
        query(s, b"pixel", b"@pixel ")
        query(s, b"avatar.motion", b"@avatar_motion ")
        if assets and a["source"] == "personal" and a["width"] > 0:
            query(s, b"avatar.assets", b"@avatar_assets ", 20)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["personal", "builtin"])
    parser.add_argument("--assets", action="store_true")
    parser.add_argument("--style", choices=["pixel", "original"])
    args = parser.parse_args()
    inspect(args.source, args.assets, args.style)
