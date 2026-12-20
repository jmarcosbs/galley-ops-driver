import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from bill_logo import bill_logo_path, save_bill_logo, selected_bill_logo_path
from printer_config import load_printers

tk = types.ModuleType("tkinter")
tk.Tk = object
tk.messagebox = types.ModuleType("tkinter.messagebox")
tk.ttk = types.ModuleType("tkinter.ttk")
tk.filedialog = types.ModuleType("tkinter.filedialog")
with patch.dict(sys.modules, {
    "tkinter": tk,
    "tkinter.messagebox": tk.messagebox,
    "tkinter.ttk": tk.ttk,
    "tkinter.filedialog": tk.filedialog,
}):
    from configure import ConfigurationWindow


class BillLogoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict(
            os.environ,
            {"GALLEY_PRINTER_CONFIG": str(Path(self.temp.name) / "printer-config.json")},
            clear=True,
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_selected_image_is_copied_as_png_for_the_service(self):
        source = Path(self.temp.name) / "source.jpg"
        Image.new("RGB", (24, 12), "black").save(source)

        save_bill_logo(source)

        self.assertEqual(selected_bill_logo_path(), bill_logo_path())
        with Image.open(bill_logo_path()) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (24, 12))

    def test_invalid_image_keeps_the_existing_logo(self):
        source = Path(self.temp.name) / "source.png"
        Image.new("RGB", (10, 10), "white").save(source)
        save_bill_logo(source)
        original = bill_logo_path().read_bytes()
        invalid = Path(self.temp.name) / "invalid.png"
        invalid.write_text("not an image")

        with self.assertRaises(ValueError):
            save_bill_logo(invalid)

        self.assertEqual(bill_logo_path().read_bytes(), original)

    def test_manual_logo_path_remains_available_without_selected_image(self):
        manual = Path(self.temp.name) / "manual.png"
        with patch.dict(os.environ, {"BILL_LOGO_PATH": str(manual)}):
            self.assertEqual(selected_bill_logo_path(), manual)

    def test_saving_configuration_makes_chosen_logo_available_to_service(self):
        source = Path(self.temp.name) / "chosen.png"
        Image.new("RGB", (16, 16), "black").save(source)
        window = ConfigurationWindow.__new__(ConfigurationWindow)
        selected = {"kitchen": "Cozinha", "bar": "Bar", "bill": "Caixa"}
        window.values = {role: Mock(get=Mock(return_value=name)) for role, name in selected.items()}
        window.combos = {"kitchen": {"values": tuple(selected.values())}}
        window.status = Mock()
        window.logo_source = source
        window.logo_value = Mock()

        self.assertTrue(window.save(announce=False))

        self.assertEqual(selected_bill_logo_path(), bill_logo_path())
        self.assertEqual(load_printers(), selected)


if __name__ == "__main__":
    unittest.main()
