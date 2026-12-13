"""Small Windows spooler operations used by the configuration window."""


def _spooler(backend=None):
    if backend is not None:
        return backend
    from win32 import win32print

    return win32print


def list_installed_printers(backend=None) -> list[str]:
    spooler = _spooler(backend)
    flags = spooler.PRINTER_ENUM_LOCAL | spooler.PRINTER_ENUM_CONNECTIONS
    entries = spooler.EnumPrinters(flags, None, 4)
    return sorted({entry["pPrinterName"] for entry in entries if entry.get("pPrinterName")}, key=str.casefold)


def send_test_page(printer_name: str, role_label: str, backend=None) -> None:
    if not printer_name:
        raise ValueError("Selecione uma impressora antes do teste.")
    spooler = _spooler(backend)
    handle = spooler.OpenPrinter(printer_name)
    document_started = False
    page_started = False
    try:
        spooler.StartDocPrinter(handle, 1, (f"Galley Ops - teste {role_label}", None, "RAW"))
        document_started = True
        spooler.StartPagePrinter(handle)
        page_started = True
        payload = (
            b"\x1b@\x1ba\x01\x1b!\x20"
            + f"Galley Ops\nTeste: {role_label}\nImpressora: {printer_name}\n\n\n".encode("ascii", "replace")
            + b"\x1dV\x00"
        )
        written = spooler.WritePrinter(handle, payload)
        if written != len(payload):
            raise OSError("O spooler recebeu apenas parte da página de teste.")
    finally:
        try:
            if page_started:
                spooler.EndPagePrinter(handle)
        finally:
            try:
                if document_started:
                    spooler.EndDocPrinter(handle)
            finally:
                spooler.ClosePrinter(handle)
