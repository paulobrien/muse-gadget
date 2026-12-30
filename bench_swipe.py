"""Repeat the 1.75C or 1.8 Home swipe benchmark. Prints timing counters only."""
import argparse
import json
import time

import serial


def query(port, command, tag=None):
    retry = 0
    prefix = b"@" + (tag or command).encode() + b" "
    until = time.monotonic() + 2
    while time.monotonic() < until:
        if time.monotonic() >= retry:
            # Only retry read-only queries. A log line can interrupt a JSON response.
            port.write(f">{command}\n".encode())
            retry = time.monotonic() + .16
        line = port.read_until(size=8192)
        if prefix in line:
            try:
                return json.loads(line.partition(prefix)[2])
            except ValueError:
                continue
    raise SystemExit(f"Missing {command} response")


def swipe(port, dest, ms, width, height):
    before = query(port, "glass")
    if before["mode"] != 1 or before["paused"] or "slide_us" not in before:
        raise SystemExit("Expected an idle Home screen with slide counters")
    x1, x2 = round(79 * width / 466), round(377 * width / 466)
    if dest != "notes":
        x1, x2 = x2, x1
    y = height // 2
    start = time.monotonic()
    port.write(f">press={x1},{y},{x2},{y},{ms}\n".encode())
    paused = None
    while time.monotonic() - start < 2.8:
        time.sleep(.027)
        after = query(port, "glass")
        elapsed = round(1000 * (time.monotonic() - start))
        if after["paused"] and paused is None:
            paused = elapsed
        if paused is not None and not after["paused"]:
            break
    else:
        raise SystemExit("Drag or snap timed out")
    if after["mode"] != 0 or after["fault"] != before["fault"]:
        raise SystemExit("Unexpected destination state or display fault")
    fields = ("slide_intervals", "slide_us", "bands", "send_us", "te_us", "wire_bytes", "wait_us",
              "render_us", "passes", "blit_us", "copy_us", "reuse_px", "reuse_us")
    counts = {k: (after[k] - before[k]) % 2**32 for k in fields if k in before}
    for key in ("drag_us", "drag_render_us"):
        if key in after:
            counts[key] = after[key]
    print(json.dumps(dict(lines=before.get("lines"), dest=dest, gesture_ms=ms, start_ms=paused, settled_ms=elapsed, **counts)), flush=True)
    port.write(b">page=face\n")
    time.sleep(1.35)
    return counts


def run(port, lines=None):
    port.write(b"\n")
    board = query(port, "status")["board"]
    if board == "Waveshare ESP32-S3-Touch-AMOLED-1.75C":
        width, height, angles, limit = 466, 466, (90,), 76
    elif board == "Waveshare ESP32-S3-Touch-AMOLED-1.8":
        width, height, angles, limit = 368, 448, (0, 180), 64
    else:
        raise SystemExit("Expected a 1.75C or 1.8")
    if lines is not None and lines > limit:
        raise SystemExit(f"Maximum strip size for this board is {limit}")
    if query(port, "notes.status", "notes")["action"]:
        raise SystemExit("Voice Notes busy")
    motion = query(port, "motion")
    if motion["angle"] not in angles:
        raise SystemExit(f"Use one of these orientations for comparison: {angles}")
    print(board, motion["angle"], "degrees")
    if motion["asleep"]:
        port.write(b"w")
    time.sleep(2)
    if lines is not None:
        port.write(f">slide.lines={lines}\n".encode())
        if query(port, "glass").get("lines") != lines:
            raise SystemExit("Could not set strip size")
    results = [swipe(port, dest, ms, width, height) for dest in ("notes", "settings") for ms in (320, 320, 320, 850, 850)]
    if query(port, "glass")["mode"] == 1 and motion["asleep"]:
        port.write(b"z")
    micros = sum(r["slide_us"] for r in results)
    if not micros:
        raise SystemExit("No measured intervals")
    print("Submitted FPS", round(sum(r["slide_intervals"] for r in results) * 1e6 / micros, 2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="USB port of the idle 1.75C or 1.8 on Home")
    parser.add_argument("--lines", type=int, choices=range(16, 77, 2), metavar="EVEN",
                        help="Volatile strip height in lines (1.8 up to 64, 1.75C up to 76)")
    args = parser.parse_args()
    with serial.Serial(port=None, baudrate=115200, timeout=.1, write_timeout=2) as device:
        device.port = args.port
        device.dtr = device.rts = False
        device.open()
        run(device, args.lines)
