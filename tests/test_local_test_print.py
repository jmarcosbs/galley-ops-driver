import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from printer_config import save_printers
from printer_diagnostics import send_local_test
from test_windows_printers import FakeSpooler


class LocalTestPrintTests(unittest.TestCase):
    def test_service_test_uses_saved_queue_and_rejects_remote_peer(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"GALLEY_PRINTER_CONFIG": str(Path(directory) / "config.json")}, clear=True):
                save_printers({"kitchen": "Cozinha USB", "bar": "Bar USB", "bill": "Caixa USB"})
                backend = FakeSpooler()

                send_local_test("kitchen", "127.0.0.1", backend)
                self.assertIn(("open", "Cozinha USB"), backend.calls)

                with self.assertRaises(PermissionError):
                    send_local_test("bill", "10.0.0.2", backend)
                self.assertNotIn(("open", "Caixa USB"), backend.calls)

    def test_rejects_unknown_role(self):
        with self.assertRaises(ValueError):
            send_local_test("any", "127.0.0.1", FakeSpooler())


if __name__ == "__main__":
    unittest.main()
