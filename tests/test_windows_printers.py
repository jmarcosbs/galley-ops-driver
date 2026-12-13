import unittest

from windows_printers import list_installed_printers, send_test_page


class FakeSpooler:
    PRINTER_ENUM_LOCAL = 2
    PRINTER_ENUM_CONNECTIONS = 4

    def __init__(self):
        self.calls = []

    def EnumPrinters(self, flags, server, level):
        self.calls.append(("enumerate", flags, server, level))
        return (
            {"pPrinterName": "Bar"},
            {"pPrinterName": "Cozinha"},
            {"pPrinterName": "Bar"},
        )

    def OpenPrinter(self, name):
        self.calls.append(("open", name))
        return 1

    def StartDocPrinter(self, handle, level, doc):
        self.calls.append(("start", doc[0], doc[2]))
        return 42

    def StartPagePrinter(self, handle):
        self.calls.append(("page",))

    def WritePrinter(self, handle, payload):
        self.calls.append(("write", payload))
        return len(payload)

    def EndPagePrinter(self, handle):
        self.calls.append(("end-page",))

    def EndDocPrinter(self, handle):
        self.calls.append(("end-doc",))

    def ClosePrinter(self, handle):
        self.calls.append(("close",))


class WindowsPrinterTests(unittest.TestCase):
    def test_lists_unique_installed_queue_names(self):
        backend = FakeSpooler()
        self.assertEqual(list_installed_printers(backend), ["Bar", "Cozinha"])
        self.assertEqual(backend.calls, [("enumerate", 6, None, 4)])

    def test_sends_raw_test_page_and_closes_job(self):
        backend = FakeSpooler()
        send_test_page("Cozinha", "Cozinha", backend)
        self.assertIn(("open", "Cozinha"), backend.calls)
        self.assertIn(("start", "Galley Ops - teste Cozinha", "RAW"), backend.calls)
        self.assertTrue(any(call[0] == "write" and b"Galley Ops" in call[1] for call in backend.calls))
        self.assertEqual(backend.calls[-3:], [("end-page",), ("end-doc",), ("close",)])

    def test_closes_handle_even_if_ending_page_fails(self):
        class PageFailure(FakeSpooler):
            def EndPagePrinter(self, handle):
                raise OSError("Falha no spooler")

        backend = PageFailure()
        with self.assertRaises(OSError):
            send_test_page("Cozinha", "Cozinha", backend)
        self.assertIn(("end-doc",), backend.calls)
        self.assertEqual(backend.calls[-1], ("close",))


if __name__ == "__main__":
    unittest.main()
