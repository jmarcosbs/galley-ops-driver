"""Entry point for the packaged Windows print service."""

import os

import uvicorn

from main import app
from service_output import configure_output_streams


def main():
    configure_output_streams()
    uvicorn.run(
        app,
        host=os.environ.get("PRINTER_HOST", "0.0.0.0"),
        port=int(os.environ.get("PRINTER_PORT", "8000")),
        log_level="info",
    )


if __name__ == "__main__":
    main()
