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
    # Each command also echoes a snapshot, often from before the audio
    # task picked it up. Don't accumulate one old reply per button press.
    link.reset_input_buffer()
    link.write(b'>molly.status\n')
    end = time.monotonic() + .45
    while time.monotonic() < end:
        raw = link.read_until(size=8192)
        if b'@molly ' in raw:
            try:
                data = json.loads(raw.partition(b'@molly ')[2])
                keys = ('state', 'count', 'busy', 'cut', 'best')
                status = {k: int(data[k]) for k in keys}
                if "film" in data:
                    status["film"] = bool(int(data["film"]))
                if "trained" in data:
                    status["trained"] = bool(int(data["trained"]))
                return status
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

    label("MUSE     /     1.75C     •     VOICE DEMO", 10, ON, True)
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
    filming = False
    timer = None
    requested_at = observed_at = None
    report = ""

    def schedule(delay, callback):
        nonlocal timer
        if timer is not None:
            root.after_cancel(timer)
        timer = root.after(delay, callback)

    def enable(enabled):
        for button in (take, test, arm, reset, film):
            button.configure(state="normal" if button in enabled else "disabled")

    def disconnect():
        nonlocal link, requested_at, observed_at, report
        requested_at = observed_at = None
        report = ""
        if link:
            link.close()
        link = None
        enable(())
        if filming or passed:
            headline.configure(text="Gadget disconnected")
            copy.configure(text="Use Settings → Sound → Filming mode on the gadget. Return to Molly to listen. Switch the screen off to stop. Reconnect USB to check the profile.")
            count.configure(text="Offline  •  The PC cannot stop a call")
            return
        headline.configure(text="Waiting for the gadget")
        copy.configure(text=f"Keep the round gadget on {port} and close any other serial monitors. Retrying…")
        count.configure(text="")

    def countdown(seconds):
        nonlocal requested_at, pending
        if seconds:
            headline.configure(text=f"Get ready… {seconds}", fg=FG)
            copy.configure(text="Wait for Speak now, then say “Hey Molly” once.")
            schedule(1000, lambda: countdown(seconds - 1))
            return
        try:
            link.write(b'>molly.take\n')
            requested_at = time.monotonic()
            pending = requested_at + .04
            headline.configure(text="Opening microphone…")
            schedule(45, poll)
        except (OSError, serial.SerialException):
            pending = 0
            disconnect()
            schedule(1500, poll)

    def send(op):
        nonlocal pending, passed, requested_at, observed_at, report
        if not link or pending:
            return
        enable(())
        requested_at = observed_at = None
        report = ""
        if op == "clear":
            passed = False
        try:
            if op in ("take", "test", "arm", "film"):
                link.write(b'w')
            if op == "take":
                # Wake first. The capture window starts only after the countdown.
                pending = float("inf")
                countdown(2)
                return
            link.write(b'>molly.' + op.encode() + b'\n')
            pending = time.monotonic() + .06
            headline.configure(text="Getting ready…")
            schedule(65, poll)
        except (OSError, serial.SerialException):
            pending = 0
            disconnect()
            schedule(1500, poll)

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
    film = tk.Button(root, text="Start filming  ·  15 min", font=("Segoe UI", 12, "bold"),
                     command=lambda: send("film"), relief="flat", cursor="hand2",
                     bg=ON, fg=DARK, disabledforeground="#577880", pady=10, takefocus=False)
    film.pack(fill="x")
    enable(())
    label("Only live calls send audio to Muse. Close leaves a practised profile on the gadget. Clear erases it. Screen off ends filming.", 10, DIM, height=3)

    def update(data):
        nonlocal passed, last, filming, requested_at, observed_at, report
        filming = data.get("film", False)
        supported = "film" in data
        state, n = data["state"], data["count"]
        if state == OFF or n < 3:
            passed = False
        if "trained" in data:
            passed = data["trained"]
        elif state == PASS:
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
        if supported and passed:
            messages[PASS] = messages[READY] = ("Ready to film", "Click Start filming here or unplug and use Settings → Sound → Filming mode. Your profile lasts 30 minutes between sessions.")
        if filming:
            messages[LIVE] = ("Ready to unplug", "On Home, say “Hey Molly” and wait for the call to connect. Pause two seconds between calls. Stop in Settings → Sound → Filming mode.")
            messages[HIT] = ("Wake phrase detected", "End the call on the gadget. Wait two seconds after the audio stops, then say “Hey Molly” for another take.")
        if requested_at is not None:
            now = time.monotonic()
            if state == TAKE:
                if observed_at is None:
                    observed_at = now
                report = f"Listening  •  {now-observed_at:.1f} s"
            else:
                cue = f"{now-observed_at:.1f} s" if observed_at is not None else "missed"
                report = f"Total {now-requested_at:.1f} s  •  Prompt {cue}"
                requested_at = observed_at = None
        title, hint = messages[state]
        headline.configure(text=title, fg=ON if state in (TAKE, TEST, LIVE, PASS) else FG)
        copy.configure(text=hint)
        count.configure(text=f"{n} of 3 examples     •     " + ("Microphone test" if state in (TEST, TAKE) else
                        "Live call enabled" if state in (LIVE, HIT) else "Live trigger off"))
        if report and state in (TAKE, READY, QUIET, LENGTH):
            count.configure(text=f"{n} of 3 examples  •  {report}")
        if filming:
            count.configure(text="Filming  •  Repeated calls enabled")
        choices = (arm, test, reset, film) if supported else (arm, test, reset)
        enable((reset,) if filming else () if state == HIT else (reset,) if state in (LIVE, TAKE, TEST) else
               (take, reset) if n < 3 else choices if passed else (test, reset))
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
        schedule(65 if pending or last == TAKE else 120 if last in (TEST, LIVE) else 600 if link else 1500, poll)

    def close():
        if link:
            try:
                if not passed:
                    link.write(b'>molly.clear\n')
                elif not filming:
                    link.write(b'>molly.cancel\n')
                link.flush()
            except serial.SerialException:
                pass
            link.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    schedule(100, poll)
    root.after(250, root.lift)
    root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True)
    show(parser.parse_args().port)
