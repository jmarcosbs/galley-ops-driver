"""Local-only test printing executed by the Windows service account."""

from ipaddress import ip_address

from printer_config import ROLES, printer_for
from windows_printers import send_test_page


LABELS = {"kitchen": "Cozinha", "bar": "Bar / copa", "bill": "Fechamento de conta"}


def send_local_test(role: str, client_host: str, backend=None) -> None:
    try:
        loopback = ip_address(client_host).is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        raise PermissionError("O teste de impressão está disponível apenas no próprio computador.")
    if role not in ROLES:
        raise ValueError(f"Função de impressão desconhecida: {role}")
    send_test_page(printer_for(role), LABELS[role], backend)
