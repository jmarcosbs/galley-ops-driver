"""Ensure Windows service pipes can carry Unicode request logs."""

import sys


def configure_output_streams():
    # WinSW redireciona stdout/stderr para pipes, que podem usar cp1252.
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
