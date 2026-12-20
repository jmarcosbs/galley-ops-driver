"""Finalize a Windows spooler job without hiding submission errors."""
import sys


def finish_spooler_job(api, handle, page_started, doc_started):
    original_error = sys.exc_info()[0] is not None
    failure = None
    if handle:
        operations = []
        if page_started:
            operations.append(api.EndPagePrinter)
        if doc_started:
            operations.append(api.EndDocPrinter)
        operations.append(api.ClosePrinter)
        for operation in operations:
            try:
                operation(handle)
            except Exception as exc:
                failure = failure or exc
    if failure is not None and not original_error:
        raise RuntimeError("Falha ao finalizar trabalho no spooler") from failure
