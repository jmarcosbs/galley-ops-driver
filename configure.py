"""Desktop configuration window for the Galley Ops print agent."""

import tkinter as tk
import json
import os
from tkinter import filedialog, messagebox, ttk
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from log_viewer import LogWindow
from queue_viewer import QueueWindow
from bill_logo import save_bill_logo, selected_bill_logo_path
from printer_config import ROLES, load_printers, save_printers
from windows_printers import list_installed_printers


LABELS = {"kitchen": "Cozinha", "bar": "Bar / copa", "bill": "Fechamento de conta"}


class ConfigurationWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.queue_window = None
        self.log_window = None
        self.logo_source = None
        root.title("Galley Ops - Impressoras")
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

        self.logo_value = tk.StringVar(value=str(selected_bill_logo_path() or "Nenhuma logo selecionada"))
        ttk.Label(frame, text="Logo da conta (opcional)").grid(row=5, column=0, sticky="w", pady=6)
        ttk.Entry(frame, textvariable=self.logo_value, state="readonly", width=46).grid(
            row=5, column=1, sticky="ew", pady=6
        )
        ttk.Button(frame, text="Escolher imagem", command=self.choose_logo).grid(
            row=5, column=2, padx=(10, 0), pady=6
        )

        self.status = tk.StringVar(value="")
        ttk.Label(frame, textvariable=self.status, wraplength=540).grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(16, 12)
        )
        actions = ttk.Frame(frame)
        actions.grid(row=7, column=0, columnspan=3, sticky="e")
        ttk.Button(actions, text="Atualizar lista", command=self.refresh).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(actions, text="Salvar", command=self.save).grid(row=0, column=1)
        ttk.Button(actions, text="Ver logs", command=self.show_logs).grid(row=0, column=2, padx=(8, 0))
        ttk.Button(actions, text="Fila de impressão", command=self.show_queue).grid(row=0, column=3, padx=(8, 0))

        try:
            for role, name in load_printers().items():
                self.values[role].set(name)
        except ValueError as exc:
            messagebox.showerror("Configuração inválida", str(exc), parent=root)
        self.refresh()

    def choose_logo(self):
        chosen = filedialog.askopenfilename(
            parent=self.root,
            title="Escolher logo da conta",
            filetypes=[("Imagens", "*.png *.jpg *.jpeg *.bmp"), ("Todos os arquivos", "*.*")],
        )
        if chosen:
            self.logo_source = chosen
            self.logo_value.set(chosen)

    def show_queue(self):
        if self.queue_window is None or not self.queue_window.window.winfo_exists():
            self.queue_window = QueueWindow(self.root)
        else:
            self.queue_window.window.lift()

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
            if self.logo_source:
                save_bill_logo(self.logo_source)
            save_printers(selected)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Não foi possível salvar", str(exc), parent=self.root)
            return False
        self.logo_source = None
        self.logo_value.set(str(selected_bill_logo_path() or "Nenhuma logo selecionada"))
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
