# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path
import tempfile
import unittest

from battery_report import BOARDS, capture, charger_settings, request, write_report


class Port:
    def __init__(self, history):
        self.history = iter(history)
        self.commands = []

    def write(self, command):
        self.commands.append(command)
        if command == b">power.history\n":
            self.lines = iter(next(self.history))
            return
        answers = {
            b">status\n": ("status", {"board": next(iter(BOARDS)), "device": {
                "fw": "1.3.8+g12345678", "wifi": {"ssid": "PRIVATE"}}}),
            b">power.live\n": ("power.live", dict(
                battery_pct=95, battery_mv=4170, usb=True, charging=False, charge_done=True,
                phase="done", target_mv=4200, target_code=3, dcdc_mask=1, ldo_mask=1,
                rails=["DCDC1", "ALDO1"])),
            b">power\n": ("power", {"started": False, "other": "PRIVATE"}),
        }
        tag, data = answers[command]
        lines = [b"unrelated PRIVATE log\n"]
        if command == b">power\n":
            lines.append(b'@power.saved {"started":true,"secs":1800,"heap":"PRIVATE"}\n')
        self.lines = iter(lines + [f"@{tag} {json.dumps(data)}\n".encode()])

    def read_until(self, size):
        return next(self.lines)


HEADER = b'@power.history {"count":2,"storage_ok":true}\n'
ROWS = [HEADER, b"@power.point [0,300,3950,92,8]\n",
        b"@power.point [1,600,3900,90,0]\n", b"@power.end 2\n"]


class ReportTest(unittest.TestCase):
    def test_charger_registers(self):
        raw = dict(status1=0x2b, status2=0x2b, vindpm=6, iin=4,
                   icc=9, iterm=0x11, timer=0xe6)
        c = charger_settings(raw)
        self.assertTrue(c["thermal_regulation"] and c["input_current_limited"] and c["input_voltage_limited"])
        self.assertEqual((c["input_limit_mv"], c["input_limit_ma"]), (4360, 1500))
        self.assertEqual((c["charge_limit_ma"], c["termination_ma"]), (300, 25))
        self.assertTrue(c["termination_enabled"] and c["timer_enabled"] and c["timer_slows_in_regulation"])
        self.assertEqual((c["timer_hours"], c["precharge_minutes"]), (12, 60))
        c = charger_settings(dict(raw, icc=17, iterm=15, timer=0, iin=7))
        self.assertFalse(c["termination_enabled"] or c["timer_enabled"])
        for key in ("charge_limit_ma", "termination_ma", "input_limit_ma"):
            self.assertIsNone(c[key])
        self.assertIsNone(charger_settings(dict(raw, iterm=256)))

    def test_export_and_allowlist(self):
        port = Port([ROWS])
        data = capture(port)
        self.assertIsNone(data["charger"])
        self.assertEqual(data["points"], [[300, 3950, 92, 8], [600, 3900, 90, 0]])
        self.assertTrue(data["live"]["charge_done"])
        self.assertEqual(data["saved_run"]["secs"], 1800)
        self.assertNotIn("PRIVATE", json.dumps(data))
        self.assertEqual(port.commands, [b">status\n", b">power.live\n", b">power\n", b">power.history\n"])
        with tempfile.TemporaryDirectory() as folder:
            data["live"]["phase"] = "</script>"
            filename = write_report([data], Path(folder))
            html = filename.read_text(encoding="utf8")
            self.assertEqual(html.count("</script>"), 1)
            self.assertNotIn("/*READINGS*/", html)
            self.assertNotIn("PRIVATE", html)

    def test_full_history(self):
        rows = [b'@power.history {"count":300,"storage_ok":false}\n']
        rows += [f"@power.point [{i},{i*300},3940,82,0]\n".encode() for i in range(300)]
        rows.append(b"@power.end 300\n")
        points, storage = request(Port([rows]), "power.history")
        self.assertFalse(storage)
        self.assertEqual(len(points), 300)
        self.assertEqual(points[-1][0], 89700)

    def test_incomplete_history_retries(self):
        port = Port([ROWS[:2] + ROWS[-1:], ROWS])
        self.assertEqual(len(request(port, "power.history")[0]), 2)
        self.assertEqual(len(port.commands), 2)

    def test_repeated_header(self):
        port = Port([ROWS[:2] + ROWS])
        # A repeated header is valid only when followed by an entire new snapshot.
        self.assertEqual(len(request(port, "power.history")[0]), 2)

    def test_corrupt_history_rejected(self):
        bad = [HEADER, ROWS[2], ROWS[2], ROWS[3]]
        with self.assertRaises(RuntimeError):
            request(Port([bad, bad]), "power.history")
