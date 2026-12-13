"""Desktop configuration window for the Galley Ops print agent."""

import tkinter as tk
import json
import os
from tkinter import messagebox, ttk
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from log_viewer import LogWindow
from printer_config import ROLES, load_printers, save_printers
from windows_printers import list_installed_printers


LABELS = {"kitchen": "Cozinha", "bar": "Bar / copa", "bill": "Fechamento de conta"}


class ConfigurationWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.log_window = None
        root.title("Galley Ops · Impressoras")
        root.resizable(False, False)

        frame = ttk.Frame(root, padding=20)
        frame.grid(sticky="nsew")
        ttk.Label(frame, text="Configuração das impressoras", font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 6)
        )
        ttk.Label(
            frame,
            text="Escolha as filas instaladas no Windows. A conta também imprime o relatório.",
            wraplength=540,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 18))

        self.values = {role: tk.StringVar() for role in ROLES}
        self.combos = {}
        for row, role in enumerate(ROLES, start=2):
            ttk.Label(frame, text=LABELS[role]).grid(row=row, column=0, sticky="w", padx=(0, 14), pady=6)
            combo = ttk.Combobox(frame, textvariable=self.values[role], state="readonly", width=44)
            combo.grid(row=row, column=1, sticky="ew", pady=6)
            self.combos[role] = combo
            ttk.Button(frame, text="Testar", command=lambda chosen=role: self.test(chosen)).grid(
                row=row, column=2, padx=(10, 0), pady=6
            )

        self.status = tk.StringVar(value="")
        ttk.Label(frame, textvariable=self.status, wraplength=540).grid(
            row=5, column=0, columnspan=3, sticky="w", pady=(16, 12)
        )
        actions = ttk.Frame(frame)
        actions.grid(row=6, column=0, columnspan=3, sticky="e")
        ttk.Button(actions, text="Atualizar lista", command=self.refresh).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(actions, text="Salvar", command=self.save).grid(row=0, column=1)
        ttk.Button(actions, text="Ver logs", command=self.show_logs).grid(row=0, column=2, padx=(8, 0))

        try:
            for role, name in load_printers().items():
                self.values[role].set(name)
        except ValueError as exc:
            messagebox.showerror("Configuração inválida", str(exc), parent=root)
        self.refresh()

    def show_logs(self):
        if self.log_window is None or not self.log_window.window.winfo_exists():
            self.log_window = LogWindow(self.root)
        else:
            self.log_window.window.lift()
            self.log_window.window.focus_set()

    def refresh(self):
        try:
            names = list_installed_printers()
        except Exception as exc:
            messagebox.showerror("Impressoras indisponíveis", str(exc), parent=self.root)
            return
        for combo in self.combos.values():
            combo["values"] = names
        missing = [LABELS[role] for role in ROLES if self.values[role].get() and self.values[role].get() not in names]
        self.status.set(
            "Impressoras não encontradas: " + ", ".join(missing) if missing
            else f"{len(names)} impressora(s) encontrada(s)."
        )

    def save(self, announce=True):
        selected = {role: self.values[role].get() for role in ROLES}
        available = set(self.combos["kitchen"]["values"])
        if any(name not in available for name in selected.values()):
            messagebox.showerror("Seleção inválida", "Selecione uma impressora instalada para cada função.", parent=self.root)
            return False
        try:
            save_printers(selected)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Não foi possível salvar", str(exc), parent=self.root)
            return False
        self.status.set("Configuração salva. As próximas impressões usarão as novas escolhas.")
        if announce:
            messagebox.showinfo("Configuração salva", "As impressoras foram configuradas.", parent=self.root)
        return True

    def test(self, role: str):
        name = self.values[role].get()
        if name not in self.combos[role]["values"]:
            messagebox.showerror("Seleção inválida", "Selecione uma impressora instalada antes do teste.", parent=self.root)
            return
        if not self.save(announce=False):
            return
        port = os.environ.get("PRINTER_PORT", "8000")
        url = f"http://127.0.0.1:{port}/local/test-print/{role}"
        try:
            with urlopen(Request(url, data=b"{}", headers={"Content-Type": "application/json"}), timeout=15):
                pass
        except HTTPError as exc:
            try:
                detail = json.loads(exc.read().decode("utf-8")).get("detail", str(exc))
            except (ValueError, UnicodeError):
                detail = str(exc)
            messagebox.showerror("Falha no teste", str(detail), parent=self.root)
            return
        except (URLError, OSError) as exc:
            messagebox.showerror("Serviço indisponível", f"Não foi possível acessar o serviço local: {exc}", parent=self.root)
            return
        self.status.set(f"Teste enviado à fila {name}.")


def main():
    root = tk.Tk()
    ConfigurationWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
