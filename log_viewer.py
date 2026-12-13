"""Read bounded tails of the local WinSW logs and display them on demand."""

import sys
from pathlib import Path


LOG_FILES = {
    "Saída do serviço": "GalleyPrinterService.out.log",
    "Erros do serviço": "GalleyPrinterService.err.log",
    "Gerenciador do serviço": "GalleyPrinterService.wrapper.log",
}


def default_log_directory():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent.parent / "logs"
    return Path(__file__).resolve().parent / "logs"


def read_log_tail(path, max_bytes=128 * 1024, max_lines=500):
    """Reopen each time to tolerate rotation, without loading the entire file."""
    try:
        with Path(path).open("rb") as stream:
            size = stream.seek(0, 2)
            offset = max(0, size - max_bytes)
            stream.seek(offset)
            data = stream.read(max_bytes)
        if offset and b"\n" in data:
            data = data.split(b"\n", 1)[1]
        return "".join(data.decode("utf-8", errors="replace").splitlines(keepends=True)[-max_lines:])
    except FileNotFoundError:
        return "Este log ainda não foi criado. Aguarde o serviço registrar atividade."
    except OSError as exc:
        return f"Não foi possível ler o log: {exc}"


class LogWindow:
    def __init__(self, parent):
        # Import only when opening the UI so the reader also works without Tk.
        import tkinter as tk
        from tkinter import ttk
        from tkinter.scrolledtext import ScrolledText

        self.window = tk.Toplevel(parent)
        self.window.title("Galley Ops · Logs do driver")
        self.window.geometry("900x500")
        self.window.minsize(600, 320)
        self.directory = default_log_directory()
        self.timer = None
        self.previous = None
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Destroy>", self.on_destroy)

        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=str(self.directory), wraplength=850).pack(anchor="w", pady=(0, 8))
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(0, 8))
        self.source = tk.StringVar(value=next(iter(LOG_FILES)))
        selector = ttk.Combobox(actions, textvariable=self.source, values=list(LOG_FILES), state="readonly", width=28)
        selector.pack(side="left")
        selector.bind("<<ComboboxSelected>>", lambda event: self.refresh())
        self.follow = tk.BooleanVar(value=True)
        ttk.Checkbutton(actions, text="Atualização automática (1 s)", variable=self.follow).pack(side="left", padx=12)
        ttk.Button(actions, text="Atualizar agora", command=self.refresh).pack(side="right")
        self.text = ScrolledText(frame, wrap="none", state="disabled", font=("Consolas", 10))
        self.text.pack(fill="both", expand=True)
        ttk.Label(frame, text="Últimas 500 linhas, limitadas a 128 KiB por arquivo. Apenas leitura.").pack(anchor="w", pady=(8, 0))
        self.refresh()
        self.schedule()

    def refresh(self):
        content = read_log_tail(self.directory / LOG_FILES[self.source.get()])
        snapshot = (self.source.get(), content)
        if snapshot == self.previous:
            return
        position = self.text.yview()
        at_bottom = position[1] >= 0.99
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.configure(state="disabled")
        if self.previous is None or snapshot[0] != self.previous[0] or at_bottom:
            self.text.see("end")
        else:
            self.text.yview_moveto(position[0])
        self.previous = snapshot

    def schedule(self):
        self.timer = self.window.after(1000, self.tick)

    def tick(self):
        self.timer = None
        if self.follow.get():
            self.refresh()
        self.schedule()

    def on_destroy(self, event):
        if event.widget is self.window and self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None

    def close(self):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None
        self.window.destroy()
