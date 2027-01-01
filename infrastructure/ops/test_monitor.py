import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from infrastructure.ops import monitor


class Monitor(unittest.TestCase):
    def test_retry_and_recovery(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(monitor,"send") as send:
            file = Path(folder)/"state.json"
            url = "https://invalid.example/"
            send.side_effect = TimeoutError
            with self.assertRaises(TimeoutError):
                monitor.report(["PostgreSQL"], file, url)
            self.assertFalse(file.exists())
            send.side_effect = None
            monitor.report(["PostgreSQL"], file, url)
            monitor.report(["PostgreSQL"], file, url)
            self.assertEqual(send.call_count, 2)
            monitor.report([], file, url)
            self.assertEqual(send.call_args.args[1]["status"], "recovered")

    def test_local_failures(self):
        with patch.dict(monitor.os.environ, {"NS_HEALTH_URL":"https://invalid.example/","NS_REMOTE_ONLY":"0"}), \
             patch.object(monitor, "send"), patch.object(monitor, "sql", return_value=False), \
             patch.object(monitor.os.path, "ismount", return_value=False):
            errors = monitor.problems()
            self.assertIn("Archivage WAL", errors)
            self.assertIn("Support absent", errors)
