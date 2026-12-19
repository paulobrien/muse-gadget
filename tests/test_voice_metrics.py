import contextlib
import io
import json
import unittest
from unittest.mock import Mock

import voice_metrics as metrics


class LocalMetrics(unittest.TestCase):
    def test_numeric_rows_only(self):
        serial = Mock()
        data = dict.fromkeys(metrics.FIELDS, 1)
        prefix = b"@voice_metric "
        serial.read_until.side_effect = [
            b"private output",
            prefix + b"invalid",
            prefix + json.dumps(dict(data, rssi="unknown")).encode(),
            prefix + json.dumps(dict(data, private="discard")).encode(),
            b"@voice_metrics_done\n",
        ]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            metrics.read(serial)
        serial.write.assert_called_once_with(b"\n>voice.metrics\n")
        self.assertEqual(json.loads(out.getvalue()), data)
