"""The service must be able to write request logs through Windows pipes."""

import io
import unittest
from unittest.mock import patch

import service_output


class AgentEncodingTests(unittest.TestCase):
    def test_service_output_accepts_print_request_emoji_on_cp1252_windows(self):
        output = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        errors = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        with patch.object(service_output.sys, "stdout", output), patch.object(service_output.sys, "stderr", errors):
            service_output.configure_output_streams()
            output.write("📥 pedido recebido")
            output.flush()
            self.assertIn("📥".encode("utf-8"), output.buffer.getvalue())
            self.assertTrue(output.line_buffering)
            self.assertTrue(errors.line_buffering)
            self.assertEqual(output.encoding, "utf-8")
            self.assertEqual(errors.encoding, "utf-8")


if __name__ == "__main__":
    unittest.main()
