"""Shared printer mappings for the Windows service and configuration window."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
import os
import tempfile
from pathlib import Path


_printer_override = ContextVar("printer_override", default=None)


@contextmanager
def printer_override(name):
    token = _printer_override.set(name)
    try:
        yield
    finally:
        _printer_override.reset(token)


ROLES = ("kitchen", "bar", "bill")
ENV_NAMES = {
    "kitchen": "KITCHEN_PRINTER",
    "bar": "BAR_PRINTER",
    "bill": "BILL_PRINTER",
    "report": "REPORT_PRINTER",
}


def config_path() -> Path:
    override = os.environ.get("GALLEY_PRINTER_CONFIG")
    if override:
        return Path(override)
    program_data = os.environ.get("PROGRAMDATA")
    if program_data:
        return Path(program_data) / "GalleyOpsPrinter" / "printer-config.json"
    return Path.home() / ".galley-ops-printer" / "printer-config.json"


def load_printers() -> dict[str, str]:
    path = config_path()
    if not path.exists():
        return {role: os.environ.get(ENV_NAMES[role], "").strip() for role in ROLES}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Configuração de impressoras inválida: {path}") from exc
    if not isinstance(data, dict) or any(
        not isinstance(data.get(role), str) for role in ROLES
    ):
        raise ValueError(f"Configuração de impressoras inválida: {path}")
    return {role: data[role].strip() for role in ROLES}


def save_printers(selected: dict[str, str]) -> None:
    if any(not isinstance(selected.get(role), str) or not selected[role].strip() for role in ROLES):
        raise ValueError("Selecione as impressoras kitchen, bar e bill antes de salvar.")
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=".printer-config-",
            suffix=".tmp", delete=False,
        ) as temporary:
            temporary_name = temporary.name
            json.dump({role: selected[role].strip() for role in ROLES}, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
        os.replace(temporary_name, path)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


def printer_for(role: str) -> str:
    if _printer_override.get():
        return _printer_override.get()
    if role not in (*ROLES, "report"):
        raise ValueError(f"Tipo de impressora desconhecido: {role}")
    selected = load_printers()
    if role == "report":
        name = os.environ.get("REPORT_PRINTER", "").strip() or selected["bill"]
    else:
        name = selected[role]
    if not name:
        raise ValueError(f"Impressora {role} não configurada.")
    return name
