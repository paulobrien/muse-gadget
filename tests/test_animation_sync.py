"""Exercise local credential handling without reading real files or opening USB."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import animation_sync as sync


class AnimationSync(unittest.TestCase):
    def test_host_and_key_validation(self):
        with tempfile.TemporaryDirectory() as name, patch.object(sync, "PRIVATE", Path(name)):
            path = Path(name)
            host = "muse-avatar-sync.example.workers.dev"
            key = "7e" * 32
            (path / "worker.json").write_text(json.dumps({"DEVICE_KEY": key}))
            for value in (host + "/path", host + ".invalid", "other.example.workers.dev", host + "\nextra"):
                (path / "host.txt").write_text(value)
                with self.assertRaises(SystemExit):
                    sync.setup_command()
            (path / "host.txt").write_text(host)
            self.assertEqual(sync.setup_command(), f"avatar.cloud.set={host} {key}".encode())
            (path / "worker.json").write_text(json.dumps({"DEVICE_KEY": "invalid"}))
            with self.assertRaises(SystemExit):
                sync.setup_command()

    def test_only_filtered_counters_printed(self):
        console = Mock()
        console.read_until.side_effect = [
            b"private console output\n", b"@avatar_cloud broken\n",
            b'@avatar_cloud {"state":"current","http":200,"received":0,"installed":99,"other":"secret"}\n'
        ]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(sync.command(console, b"never-print"), "current")
        self.assertEqual(output.getvalue(), "current   HTTP 200   clip 0 B   pack 99 B\n")

    def test_timeout_does_not_echo_setup_command(self):
        with patch.object(sync.time, "monotonic", side_effect=[0, 9]):
            with self.assertRaises(SystemExit) as error:
                sync.command(Mock(), b"avatar.cloud.set=secret")
            self.assertNotIn("secret", str(error.exception))
