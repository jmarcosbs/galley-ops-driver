import importlib
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from printer_config import save_printers


class FakeWin32Print(types.ModuleType):
    def __init__(self):
        super().__init__("win32print")
        self.opened = []

    def OpenPrinter(self, name):
        if not isinstance(name, str) or not name:
            raise ValueError("Nome de impressora ausente")
        self.opened.append(name)
        return name

    def GetPrinter(self, handle, level):
        return {"Status": 0}

    def ClosePrinter(self, handle):
        pass

    def StartDocPrinter(self, handle, level, doc):
        return 1

    def StartPagePrinter(self, handle):
        pass

    def WritePrinter(self, handle, data):
        return len(data)

    def EndPagePrinter(self, handle):
        pass

    def EndDocPrinter(self, handle):
        pass


class RuntimeSelectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, {"GALLEY_PRINTER_CONFIG": str(Path(temp.name) / "config.json")}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.spooler = FakeWin32Print()
        win32 = types.ModuleType("win32")
        win32.win32print = self.spooler
        exceptions = types.ModuleType("rest_framework.exceptions")
        exceptions.APIException = Exception
        doubles = {
            "win32": win32,
            "win32.win32print": self.spooler,
            "rest_framework": types.ModuleType("rest_framework"),
            "rest_framework.exceptions": exceptions,
            "unidecode": types.ModuleType("unidecode"),
            "dotenv": types.ModuleType("dotenv"),
        }
        doubles["unidecode"].unidecode = lambda value: value
        doubles["dotenv"].load_dotenv = lambda: None
        modules = patch.dict(sys.modules, doubles)
        modules.start()
        self.addCleanup(modules.stop)
        for name in ("print_kitchen", "print_bar", "print_bill", "print_dashboard"):
            sys.modules.pop(name, None)
        self.addCleanup(lambda: [sys.modules.pop(name, None) for name in ("print_kitchen", "print_bar", "print_bill", "print_dashboard")])

    def test_changed_mappings_are_used_without_reimporting_print_modules(self):
        save_printers({"kitchen": "Cozinha A", "bar": "Bar A", "bill": "Caixa A"})
        kitchen = importlib.import_module("print_kitchen")
        bar = importlib.import_module("print_bar")
        bill = importlib.import_module("print_bill")
        dashboard = importlib.import_module("print_dashboard")
        order = {
            "id": 1, "date_time": "2026-11-20T18:30:00-03:00", "table_number": 1,
            "order_dishes": [{"dish": {"dish_name": "Prato", "department": "kitchen"}, "amount": 1, "dish_note": None}],
            "order_note": "", "waiter": "Ana", "is_outside": False,
        }
        kitchen.print_order_kitchen(order)
        save_printers({"kitchen": "Cozinha B", "bar": "Bar B", "bill": "Caixa B"})
        kitchen.print_order_kitchen(order)
        bar.print_order_bar({**order, "order_dishes": [{"dish": {"dish_name": "Suco", "department": "bar"}, "amount": 1, "dish_note": None}]})
        bill.print_order_bill({"id": 1, "table_number": 1})
        dashboard.print_dashboard_summary({"start_date": "2026-11-20", "end_date": "2026-11-20", "total_additions": 0, "total_tables": 0})

        self.assertEqual(self.spooler.opened, [
            "Cozinha A", "Cozinha A", "Cozinha B", "Cozinha B",
            "Bar B", "Bar B", "Caixa B", "Caixa B", "Caixa B", "Caixa B",
        ])


if __name__ == "__main__":
    unittest.main()
