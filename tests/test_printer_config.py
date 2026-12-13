import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from printer_config import load_printers, printer_for, save_printers


class PrinterConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config_path = Path(self.temp.name) / "printer-config.json"
        self.env = patch.dict(
            os.environ,
            {"GALLEY_PRINTER_CONFIG": str(self.config_path)},
            clear=True,
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_save_then_load_role_mappings(self):
        selected = {"kitchen": "Cozinha USB", "bar": "Bar USB", "bill": "Caixa USB"}

        save_printers(selected)

        self.assertEqual(load_printers(), selected)
        self.assertEqual(json.loads(self.config_path.read_text(encoding="utf-8")), selected)

    def test_rejects_incomplete_configuration_without_overwriting_existing(self):
        selected = {"kitchen": "Cozinha", "bar": "Bar", "bill": "Caixa"}
        save_printers(selected)

        with self.assertRaises(ValueError):
            save_printers({"kitchen": "Outra", "bar": "Bar"})

        self.assertEqual(load_printers(), selected)

    def test_environment_values_support_existing_manual_installation(self):
        with patch.dict(
            os.environ,
            {"KITCHEN_PRINTER": "Cozinha", "BAR_PRINTER": "Bar", "BILL_PRINTER": "Caixa"},
        ):
            self.assertEqual(printer_for("kitchen"), "Cozinha")
            self.assertEqual(printer_for("report"), "Caixa")

    def test_saved_values_take_precedence_over_environment(self):
        save_printers({"kitchen": "Nova Cozinha", "bar": "Novo Bar", "bill": "Novo Caixa"})
        with patch.dict(os.environ, {"KITCHEN_PRINTER": "Antiga Cozinha"}):
            self.assertEqual(printer_for("kitchen"), "Nova Cozinha")

    def test_missing_or_invalid_configuration_fails_clearly(self):
        with self.assertRaisesRegex(ValueError, "kitchen"):
            printer_for("kitchen")
        self.config_path.write_text("{invalid", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "inválid"):
            load_printers()


if __name__ == "__main__":
    unittest.main()
