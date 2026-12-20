"""Local queue monitor. Reprints require an explicit operator action."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4


def local_request(path, data=None):
    port = os.environ.get("PRINTER_PORT", "8000")
    body = json.dumps(data).encode() if data is not None else None
    request = Request(
        f"http://127.0.0.1:{port}{path}", data=body,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=3) as response:
        return json.load(response)


class QueueWindow:
    def __init__(self, parent):
        import tkinter as tk
        from tkinter import ttk

        self.window = tk.Toplevel(parent)
        self.window.title("Galley Ops · Fila de impressão")
        self.window.geometry("900x420")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.timer = None
        self.jobs = {}
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill="both", expand=True)
        columns = ("created_at", "role", "printer", "status", "job_key")
        self.table = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        for key, title, width in zip(columns,
                ("Recebido (UTC)", "Tipo", "Impressora", "Estado", "Chave"),
                (145, 70, 145, 95, 350)):
            self.table.heading(key, text=title)
            self.table.column(key, width=width)
        self.table.pack(fill="both", expand=True)
        self.status = tk.StringVar()
        ttk.Label(frame, textvariable=self.status).pack(anchor="w", pady=6)
        ttk.Button(frame, text="Reimprimir selecionado", command=self.reprint).pack(anchor="e")
        self.refresh()

    def refresh(self):
        try:
            rows = local_request("/local/queue")
        except (OSError, ValueError, URLError):
            self.status.set("Serviço de impressão indisponível.")
        else:
            selected = self.table.selection()
            self.table.delete(*self.table.get_children())
            self.jobs = {}
            for row in rows:
                key = row["job_key"]
                self.jobs[key] = row
                self.table.insert("", "end", iid=key, values=tuple(
                    row[k] for k in ("created_at", "role", "printer", "status", "job_key")
                ))
            if selected and selected[0] in self.jobs:
                self.table.selection_set(selected[0])
            self.status.set("submitted = enviado ao spooler. uncertain = revisar antes de reimprimir.")
        self.timer = self.window.after(3000, self.refresh)

    def reprint(self):
        from tkinter import messagebox
        selection = self.table.selection()
        if not selection:
            return
        key = selection[0]
        if self.jobs[key]["status"] in ("pending", "printing"):
            messagebox.showwarning("Trabalho em andamento", "Aguarde a conclusão do trabalho.", parent=self.window)
            return
        if not messagebox.askyesno("Confirmar reimpressão",
                "Confira o papel e a fila do Windows. Deseja enviar outra cópia?", parent=self.window):
            return
        try:
            local_request("/local/queue/reprint", {"job_key": key, "request_id": str(uuid4())})
        except (OSError, ValueError, HTTPError, URLError) as exc:
            messagebox.showerror("Falha na reimpressão",
                f"Confira a fila antes de tentar novamente. {type(exc).__name__}", parent=self.window)

    def close(self):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
        self.window.destroy()
