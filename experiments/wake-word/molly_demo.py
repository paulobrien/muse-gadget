"""Local USB controller for the round phrase demo. Only status integers leave the device."""
import argparse
import json
import time
import tkinter as tk
import serial
from serial.tools.list_ports import comports

OFF, TAKE, READY, TEST, PASS, LIVE, HIT, QUIET, LENGTH, MISS, BLOCKED = range(11)
BG, FG, DIM, ON, DARK = "#111821", "#f4f8ff", "#bac8dc", "#89efd2", "#091622"


def read_status(link):
    link.write(b'>molly.status\n')
    end = time.monotonic() + .45
    while time.monotonic() < end:
        raw = link.read_until(size=8192)
        if b'@molly ' in raw:
            try:
                data = json.loads(raw.partition(b'@molly ')[2])
                keys = ('state', 'count', 'busy', 'cut', 'best')
                return {k: int(data[k]) for k in keys}
            except (ValueError, KeyError, TypeError):
                continue
    return None


def show(port):
    root = tk.Tk()
    root.title("Hey Molly  ·  Round gadget")
    root.configure(bg=BG, padx=28, pady=25)
    root.resizable(False, False)

    def label(message, size, color, bold=False, height=1):
        obj = tk.Label(root, text=message, fg=color, bg=BG, justify="left",
                       anchor="w", height=height, wraplength=515,
                       font=("Segoe UI", size, "bold" if bold else "normal"))
        obj.pack(anchor="w", fill="x", pady=4)
        return obj

    label("MUSE     /     1.75C     •     USB DEMO", 10, ON, True)
    headline = label("Connecting…", 24, FG, True)
    copy = label("", 12, DIM, height=3)
    count = label("", 11, ON, True)
    actions = tk.Frame(root, bg=BG)
    actions.pack(fill="x", pady=(14, 12))
    link = None
    passed = False
    pending = 0
    failures = 0
    last = OFF

    def enable(enabled):
        for button in (take, test, arm, reset):
            button.configure(state="normal" if button in enabled else "disabled")

    def disconnect():
        nonlocal link, passed
        if link:
            link.close()
        link = None
        passed = False
        enable(())
        headline.configure(text="Waiting for the gadget")
        copy.configure(text=f"Keep the round gadget on {port} and close any other serial monitors. Retrying…")
        count.configure(text="")

    def send(op):
        nonlocal pending, passed
        if not link or pending:
            return
        enable(())
        if op == "clear":
            passed = False
        try:
            if op in ("take", "test", "arm"):
                link.write(b'w')
            link.write(b'>molly.' + op.encode() + b'\n')
            pending = time.monotonic() + .20
            headline.configure(text="Getting ready…")
        except serial.SerialException:
            pending = 0
            disconnect()

    def button(title, action, primary=False):
        b = tk.Button(actions, text=title, font=("Segoe UI", 11, "bold"),
                      command=lambda: send(action), relief="flat", cursor="hand2",
                      bg=ON if primary else "#263548", fg=DARK if primary else FG,
                      disabledforeground="#577880", activebackground="#d1fff1",
                      padx=12, pady=10, takefocus=False)
        b.pack(side="left", padx=(0, 7))
        return b

    take = button("Train 1 of 3", "take", True)
    test = button("Practice", "test")
    arm = button("Arm one call", "arm")
    reset = button("Clear", "clear")
    enable(())
    label("Training and practice stay on the gadget. Only a live call sends audio to Muse. Close this window to clear the examples.", 10, DIM, height=3)

    def update(data):
        nonlocal passed, last
        state, n = data["state"], data["count"]
        if state == OFF or n < 3:
            passed = False
        if state == PASS:
            passed = True
        take.configure(text=f"Train {min(n+1, 3)} of 3" if n < 3 else "Trained")
        messages = {
            OFF: ("Teach me “Hey Molly”", "Leave the gadget on its home screen. Click Train, then say “Hey Molly” once when you see Speak now. Use your filming distance."),
            TAKE: ("Speak now", "Say “Hey Molly” once, then stay quiet."),
            READY: ("Example saved", "Click Train again. Use the same voice, pace and distance as you will in the video."),
            TEST: ("Practice now", "Say “Hey Molly” to the gadget. This is a local rehearsal. No call will start."),
            PASS: ("Heard “Hey Molly”", "Ready to film. Click Arm one call when you’re ready. Say “Hey Molly”, wait for the call to connect, then ask your question."),
            LIVE: ("Listening for “Hey Molly”", "Armed for up to 90 seconds. Say it once, then wait for the gadget to connect before asking your question."),
            HIT: ("Wake phrase detected", "Watch the gadget for the connection. End the call on the gadget. You can arm another take afterwards."),
            QUIET: ("Too quiet", "Click Train and speak a little closer to the gadget when you see Speak now."),
            LENGTH: ("Try that example again", "Start in a quiet room. Wait for Speak now, say just “Hey Molly”, then leave a little silence."),
            MISS: ("Time’s up", "Try again at the training distance. If the pace has changed, click Clear and make three fresh examples."),
            BLOCKED: ("Check the gadget", "Go to the avatar screen. Keep USB connected, sound on and the regular wake setting off. End any active call, then try again."),
        }
        if n == 3:
            messages[READY] = (("Ready for another take", "Click Arm one call when you’re ready to film again.") if passed else
                               ("Three examples saved", "Click Practice, then say “Hey Molly” once. This check unlocks live calls."))
        title, hint = messages[state]
        headline.configure(text=title, fg=ON if state in (TAKE, TEST, LIVE, PASS) else FG)
        copy.configure(text=hint)
        count.configure(text=f"{n} of 3 examples     •     " + ("Microphone test" if state in (TEST, TAKE) else
                        "Live call enabled" if state in (LIVE, HIT) else "Live trigger off"))
        enable(() if state == HIT else (reset,) if state in (LIVE, TAKE, TEST) else
               (take, reset) if n < 3 else (arm, test, reset) if passed else (test, reset))
        last = state

    def poll():
        nonlocal link, failures, pending
        try:
            if link is None:
                if not any(d.device == port and (d.vid, d.pid) == (0x303a, 0x1001) for d in comports()):
                    raise serial.SerialException()
                conn = serial.Serial(port=None, baudrate=115200, timeout=.08, write_timeout=.4)
                conn.port = port
                conn.rts = conn.dtr = False
                conn.open()
                link = conn
                conn.write(b'\n')
            if time.monotonic() >= pending:
                data = read_status(link)
                if data and not data['busy']:
                    failures = pending = 0
                    update(data)
                elif not data:
                    failures += 1
                    if failures > 2:
                        raise serial.SerialException()
        except (OSError, serial.SerialException):
            pending = 0
            disconnect()
        root.after(120 if pending or last in (TAKE, TEST, LIVE) else 600 if link else 1500, poll)

    def close():
        if link:
            try:
                link.write(b'>molly.clear\n')
                link.flush()
            except serial.SerialException:
                pass
            link.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    root.after(100, poll)
    root.after(250, root.lift)
    root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True)
    show(parser.parse_args().port)
