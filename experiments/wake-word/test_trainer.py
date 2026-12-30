"""Run the desktop trainer against a fake serial port. No gadget required."""
import json
import time
from types import SimpleNamespace
from unittest.mock import patch

import molly_demo as app


class FakeLink:
    def __init__(self):
        self.queue = []
        self.started = []
        self.state = app.OFF
        self.count = 0

    def open(self):
        pass

    def reset_input_buffer(self):
        self.queue.clear()

    def snapshot(self):
        data = dict(state=self.state, count=self.count, busy=0, cut=0, best=0, film=0, trained=0)
        return b"@molly " + json.dumps(data).encode() + b"\n"

    def write(self, message):
        if message == b">molly.take\n":
            # Simulate an old snapshot and the command echo arriving together.
            self.queue.extend([self.snapshot()] * 2)
            self.started.append(time.monotonic())
            self.state = app.TAKE
        elif message == b">molly.status\n":
            if self.state == app.TAKE and time.monotonic() - self.started[-1] >= 2.3:
                self.state = app.QUIET if len(self.started) == 1 else app.READY
                self.count = int(self.state == app.READY)
            self.queue.append(self.snapshot())
        else:
            assert message in (b"w", b"\n"), message

    def read_until(self, **kwargs):
        return self.queue.pop(0)


def exercise(root):
    root.withdraw()
    _, title, _, status, buttons, *_ = root.winfo_children()
    train = buttons.winfo_children()[0]

    def wait_until(condition):
        deadline = time.monotonic() + 5
        while not condition():
            root.update()
            time.sleep(.005)
            assert time.monotonic() < deadline, title["text"]

    try:
        wait_until(lambda: train["state"] == "normal")
        for result in ("Too quiet", "Example saved"):
            click = time.monotonic()
            train.invoke()
            assert title["text"].startswith("Get ready")
            wait_until(lambda: title["text"] == "Speak now")
            shown = time.monotonic()
            assert fake.started[-1] - click >= 1.98
            assert shown - fake.started[-1] < .25
            wait_until(lambda: title["text"] == result)
            assert time.monotonic() - shown >= 2
            assert "Prompt" in status["text"]
            print(result, status["text"])
        assert len(fake.started) == 2
    finally:
        root.destroy()


if __name__ == "__main__":
    fake = FakeLink()
    device = SimpleNamespace(device="fake", vid=0x303a, pid=0x1001)
    with patch.object(app, "comports", return_value=[device]), \
            patch.object(app.serial, "Serial", return_value=fake), \
            patch.object(app.tk.Tk, "mainloop", exercise):
        app.show("fake")
