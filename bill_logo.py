"""Logo selection shared by the desktop app and the Windows print service."""

import os
import tempfile
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from printer_config import config_path


def bill_logo_path() -> Path:
    return config_path().parent / "bill-logo.png"


def selected_bill_logo_path() -> Path | None:
    stored = bill_logo_path()
    if stored.is_file():
        return stored
    manual = os.environ.get("BILL_LOGO_PATH", "").strip()
    return Path(manual) if manual else None


def save_bill_logo(source: str | Path) -> Path:
    destination = bill_logo_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_name = None
    try:
        with Image.open(source) as image:
            image.load()
            normalized = image.convert("RGB")
        with tempfile.NamedTemporaryFile(
            suffix=".png", prefix=".bill-logo-", dir=destination.parent, delete=False
        ) as temporary:
            temporary_name = temporary.name
        normalized.save(temporary_name, format="PNG")
        os.replace(temporary_name, destination)
        return destination
    except (OSError, UnidentifiedImageError, ValueError) as exc:
        raise ValueError(f"Não foi possível carregar a imagem da logo: {exc}") from exc
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)
