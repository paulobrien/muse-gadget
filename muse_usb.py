"""Local USB console for this board. Never pass or print raw serial data or credentials."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import time

import serial
from serial.tools.list_ports import comports

BOARD = "Waveshare ESP32-S3-Touch-AMOLED-1.8"
DEVICE_FILE = Path(__file__).resolve().parent / ".local" / "device.json"


def device_settings():
    """Read only local device identifiers. Never accept a token in this file."""
    try:
        settings = json.loads(DEVICE_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise SystemExit("Missing or unreadable .local/device.json. See README.md.") from None
    if not isinstance(settings, dict) or set(settings) != {"usb_serial", "original_sha256"}:
        raise SystemExit("Expected only usb_serial and original_sha256 in .local/device.json.")
    for key, length in (("usb_serial", 12), ("original_sha256", 64)):
        value = settings[key]
        if not isinstance(value, str) or len(value) != length or not re.fullmatch(r"[0-9a-fA-F]+", value):
            raise SystemExit(f"Invalid {key} in .local/device.json.")
    return settings["usb_serial"].upper(), settings["original_sha256"].lower()


def port_name():
    usb_serial, _ = device_settings()
    matches = [p.device for p in comports() if (p.vid, p.pid) == (0x303A, 0x1001)
               and (p.serial_number or "").replace(":", "").upper() == usb_serial]
    if len(matches) != 1:
        raise SystemExit("Expected USB board not found. Check the cable and close other monitors.")
    return matches[0]


def connect(port):
    s = serial.Serial(port=None, baudrate=115200, timeout=0.25, write_timeout=2)
    s.dtr = s.rts = False
    s.port = port
    s.open()
    return s


def set_clock(port):
    """Copy local wall time and UTC offset to an explicitly selected Muse board."""
    if port not in {p.device for p in comports() if (p.vid, p.pid) == (0x303A, 0x1001)}:
        raise SystemExit("Select a connected ESP32 USB port with --port.")
    with connect(port) as s:
        s.write(b"\n>status\n")
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            line = s.read_until(size=12288)
            if b"@status " not in line:
                continue
            try:
                board = json.loads(line.split(b"@status ", 1)[1])["board"]
            except (ValueError, KeyError, TypeError):
                continue
            if board in ("Waveshare ESP32-S3-Touch-AMOLED-1.75C", "Waveshare ESP32-S3-Touch-AMOLED-1.8"):
                break
        else:
            raise SystemExit("No recognised Muse board. No change made.")
        now = datetime.now().astimezone()
        minutes = int(now.utcoffset().total_seconds() / 60)
        s.write(f"\n>clock={int(now.timestamp())},{minutes}\n".encode("ascii"))
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if b"@clock set" in s.read_until(size=4096):
                print(f"{board} on {port} set to {now:%H:%M %z}")
                return
        raise SystemExit("No clock acknowledgement from this firmware.")


def status_line(line):
    if b"@status " not in line:
        return None
    try:
        data = json.loads(line.split(b"@status ", 1)[1])
        if data["board"] != BOARD:
            raise SystemExit("Unexpected firmware profile. Stopping.")
        dev = data["device"]
        fw = dev["fw"]
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:\+g[0-9a-f]+(?:\.dirty)?)?", fw):
            raise SystemExit("Unrecognised firmware version.")
        parts = [BOARD, fw]
        for key, val in (("BLE", dev.get("name")), ("Wi-Fi", dev["wifi"]["state"]),
                         ("Link", dev["link"]["state"])):
            if isinstance(val, str) and re.fullmatch(r"[A-Za-z0-9 _.-]{1,32}", val):
                parts.append(f"{key}={val}")
        parts.append("paired=" + str(dev["link"]["paired"] is True))
        for k in ("battery", "speaker", "volume", "mic_gain", "brightness", "sleep"):
            if isinstance(dev.get(k), (int, bool)):
                parts.append(f"{k}={dev[k]}")
        return " | ".join(parts)
    except (ValueError, TypeError, KeyError):
        return None


def live_event(line):
    """Only retain phase, timings and counts. Discard call IDs and response bodies."""
    voice = line.partition(b"muse_voice: ")[2]
    if voice.startswith(b"call: full duplex (software echo cancellation)"):
        return "Call full duplex with software echo cancellation"
    if voice.startswith(b"call: half duplex ("):
        return "Call half duplex"
    if voice.startswith(b"echo probe: inconclusive"):
        return "Echo delay inconclusive"
    if m := re.match(rb"echo probe: delay=(\d{2,3}) ms correlation=(\d{1,3})%", voice):
        ms, score = map(int, m.groups())
        if 20 <= ms < 200 and ms % 4 == 0 and 60 <= score <= 100:
            return f"Echo delay {ms} ms, correlation {score}%"
    aec = line.partition(b"muse_aec: ")[2]
    if m := re.match(rb"software AEC ready: reference delay (\d{2,3}) ms", aec):
        delay = int(m[1])
        if 20 <= delay <= 200 and delay % 20 == 0:
            return f"Echo cancellation ready, reference delay {delay} ms"
    if aec.startswith(b"software AEC unavailable"):
        return "Echo cancellation unavailable, using half duplex"
    message = line.partition(b"muse_call: ")[2]
    if message.startswith(b"barge-in from the device: "):
        return "Reply interrupted on gadget"
    if message.startswith(b"calling:"):
        return "Live call requested"
    if m := re.match(rb"call \S+ (live after \d+ ms)", message):
        return "Call " + m[1].decode()
    if m := re.match(rb"call \S+ ended: ([A-Z ':]{1,40} after [0-9.]+s; \d+ audio frames played, \d+ dropped, \d+ bad audio)", message):
        return m[1].decode()
    if m := re.match(rb"(realtime: HTTP \d+ after \d+ ms|realtime stream (?:ended|failed) \(HTTP \d+\)|response done(?:\: (?:completed|failed|cancelled|incomplete))?|no memory for calls|session_control stop|end-call not confirmed \(HTTP \d+\)|reply dropped|server error)", message):
        return "Call " + m[1].decode()
    return None


def echo_summary(delays):
    """Suggest a starting delay only for a repeatable echo. Never change the device."""
    if not delays:
        return None
    mid = sorted(delays)[len(delays) // 2]
    cluster = [value for value in delays if abs(value - mid) <= 4]
    if len(cluster) < 3 or 4 * len(cluster) < 3 * len(delays):
        return "Echo delay needs more consistent measurements. Keep half duplex."
    # Use whole chunks at or below the shortest stable estimate. The adaptive
    # filter can compensate for a slightly early reference, not a late one.
    chunks = min(cluster) // 20
    return (f"Echo delay around {mid} ms ({len(cluster)}/{len(delays)} consistent). "
            f"Trial reference {chunks} x 20 ms. Confirm in another call before enabling.")


def monitor(seconds, port=None):
    port = port or port_name()
    stop = time.monotonic() + seconds
    seen = set()
    got_status = False
    delays = []
    while time.monotonic() < stop:
        try:
            with connect(port) as s:
                next_query = 0
                while time.monotonic() < stop:
                    if time.monotonic() >= next_query:
                        s.write(b"\n>status\n")
                        next_query = time.monotonic() + (6 if got_status else 2)
                    line = s.read_until(size=4096)
                    result = status_line(line)
                    if result:
                        got_status = True
                    elif result := live_event(line):
                        if match := re.fullmatch(r"Echo delay (\d+) ms, correlation \d+%", result):
                            delays.append(int(match[1]))
                        print(result, flush=True)
                        continue
                    elif b"muse_call: " in line:
                        continue
                    elif b"link.heartbeat: hb " in line:
                        result = "Heartbeat " + " ".join(x.decode() for x in re.findall(
                            rb"\b(?:t|setup|wifi|ws|raw|ble|int|dma|psram)=[a-zA-Z0-9_./-]{1,24}", line))
                    elif b"link.avatar:" in line:
                        result = "Avatar " + " ".join(x.decode() for x in re.findall(
                            rb"(?:ready \d+x\d+|(?:ms|peak|saved)=\d+|decode [a-z_]+|unchanged)", line))
                    elif b"SDK token:" in line:
                        result = "SDK token " + ("present" if b"48 chars" in line else "absent")
                    elif b"Touch CST816S " in line and b"found" in line:
                        result = "V2 touch detected via CST816S driver"
                    elif b"Touch FT5x06 " in line and b"found" in line:
                        result = "V1 touch detected via FT5x06 driver"
                    elif b"Touch not found" in line:
                        result = "Touch controller missing"
                    # Stock chat uses silent samples to pace text (muse_chat_session.cpp, start_tts).
                    elif m := re.search(rb"muse reply: ([0-9.]+s) of audio", line):
                        result = "Reply caption duration " + m[1].decode()
                    elif m := re.search(rb"\b(PTT (?:down|up)|recorded [0-9.]+s|reply progress: (?:complete|incomplete)|write_errors=\d+)", line):
                        result = m[1].decode()
                    elif m := re.search(rb"link\.wifi: (?:station )?(disconnected reason=\d+|join failed: [a-z_]+)", line):
                        result = "Wi-Fi " + m[1].decode()
                    elif m := re.search(rb"([EW]) \(\d+\) (phy_init|gpio|i2s_common): ([\x20-\x7e]+)", line):
                        if b"mgst_" not in line and b"token" not in line.lower():
                            result = f"{m[1].decode()} {m[2].decode()} {m[3][:160].decode()}"
                    elif b"muse_audio:" in line and b"mgst_" not in line and b"token" not in line.lower():
                        if b"Hz" in line or b"codec" in line:
                            result = "Audio " + line.split(b"muse_audio:", 1)[1][:140].decode(errors="ignore").strip()
                    elif b"link.main: boot: " in line:
                        m = re.search(rb"boot: ([A-Za-z -]+);", line)
                        result = "Boot " + (m[1].decode() if m else "observed")
                    elif b"Guru Meditation" in line or b"panic'ed" in line or b"abort() was called" in line:
                        raise SystemExit("Device panic detected")
                    else:
                        # Only emit known hardware identifiers and diagnostic tags.
                        tags = re.findall(rb"(?i)CST8[12]\d\w?|CO5300|FT3168|FT5X06|SH8601|ES8311|AXP2101|368x448|QMI8658|MuseGadget-[0-9a-f]{6}", line)
                        err = re.search(rb"[EW] \(\d+\) ([A-Za-z0-9._ -]{1,38}): ", line)
                        result = (" ".join(x.decode() for x in tags) if tags else
                                  "Diagnostic " + err[1].decode() if err else None)
                    if result and result not in seen:
                        print(result, flush=True)
                        seen.add(result)
        except serial.SerialException:
            time.sleep(0.25)
    if not got_status:
        raise SystemExit("No valid Muse status received.")
    if summary := echo_summary(delays):
        print(summary, flush=True)


def provision():
    import tkinter as tk
    from tkinter import simpledialog, messagebox
    port = port_name()
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    while True:
        token = simpledialog.askstring("Muse Gadget | Local USB setup",
            f"{BOARD} on {port}\n\nEnter your Muse SDK token. It will be stored on the board.\n"
            "This tool does not save a copy to your PC.", show="*", parent=root)
        if token is None:
            raise SystemExit("Cancelled. No token sent.")
        token = token.strip()
        if re.fullmatch(r"mgst_[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]", token):
            break
        messagebox.showwarning("Check token", "Expected a complete 48-character Muse SDK token.", parent=root)
    root.destroy()
    with connect(port_name()) as s:
        for _ in range(6):
            s.write(b"\n>status\n")
            until = time.monotonic() + 2
            while time.monotonic() < until:
                if status_line(s.read_until(size=4096)):
                    break
            else:
                continue
            break
        else:
            raise SystemExit("No matching Muse board response. No token sent.")
        s.write(b"\n>sdk_token=" + token.encode("ascii") + b"\n")
        del token
        until = time.monotonic() + 8
        while time.monotonic() < until:
            line = s.read_until(size=4096)
            if b"@sdk_token ok" in line:
                print("Device acknowledged token storage. Restarting.", flush=True)
                return
            if b"@sdk_token error" in line:
                raise SystemExit("Device rejected token or could not store it.")
        raise SystemExit("No acknowledgement. Check device before retrying.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["monitor", "token", "clock"])
    parser.add_argument("--port", help="USB port for clock sync, e.g. COM8")
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args()
    if args.action == "clock":
        if not args.port:
            parser.error("clock requires --port")
        set_clock(args.port)
        raise SystemExit(0)
    if args.port:
        parser.error("--port is only valid for clock sync")
    if args.action == "token":
        provision()
    monitor(args.seconds)
