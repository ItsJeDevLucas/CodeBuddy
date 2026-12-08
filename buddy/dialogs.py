"""Settings and model library windows."""
import threading
import tkinter as tk

from . import catalog, llm
from . import theme as t


def window(app, title, size):
    win = tk.Toplevel(app.root, bg=t.BG)
    win.title(title)
    win.geometry(f"{size}+{max(0, app.root.winfo_x() - 40)}+{app.root.winfo_y() + 40}")
    win.attributes("-topmost", True)
    return win


def settings(app):
    win = window(app, "Code Buddy settings", "520x400")
    win.columnconfigure(1, weight=1)
    backend = tk.StringVar(value=app.cfg["backend"])
    row = tk.Frame(win, bg=t.BG)
    for value, text in [("ollama", "Ollama"), ("openai", "OpenAI-compatible API")]:
        tk.Radiobutton(row, text=text, value=value, variable=backend, bg=t.BG, fg=t.TEXT,
                       selectcolor=t.PANEL, activebackground=t.BG, activeforeground=t.TEXT,
                       highlightthickness=0).pack(side="left", padx=(0, 12))
    tk.Label(win, text="Server type", bg=t.BG, fg=t.MUTED).grid(row=0, column=0, sticky="w", padx=12, pady=8)
    row.grid(row=0, column=1, sticky="w")
    fields = {}
    labels = [("ollama_url", "Ollama address"), ("openai_url", "API address"), ("api_key", "API key"),
              ("model", "Model"), ("vision_model", "Screen model (optional)"),
              ("context", "Context size"), ("screen_interval", "Screen check (seconds)")]
    for index, (key, text) in enumerate(labels, 1):
        tk.Label(win, text=text, bg=t.BG, fg=t.MUTED).grid(row=index, column=0, sticky="w", padx=12, pady=4)
        fields[key] = t.entry(win, str(app.cfg[key]), secret=key == "api_key")
        fields[key].grid(row=index, column=1, sticky="ew", padx=(0, 12), ipady=3)
    note = tk.Label(win, text="", bg=t.BG, fg=t.RED)
    note.grid(row=9, column=0, columnspan=2)

    def save():
        values = {key: widget.get().strip() for key, widget in fields.items()}
        try:
            values["context"] = max(2048, int(values["context"]))
            values["screen_interval"] = max(15, int(values["screen_interval"]))
        except ValueError:
            note.config(text="Context size and screen check must be numbers.")
            return
        values["backend"] = backend.get()
        app.apply_settings(values)
        win.destroy()

    t.Button(win, "Save", save, bg=t.RED, hover="#e02e3a").grid(row=8, column=1, sticky="e", padx=12, pady=10)
    return win


class Library:
    def __init__(self, app):
        self.app = app
        self.win = window(app, "Model library", "540x520")
        self.vram = catalog.detect_vram_gb()
        self.busy = False
        gpu = f"Detected: {self.vram} GB VRAM" if self.vram else "No NVIDIA GPU detected"
        tk.Label(self.win, text=gpu, bg=t.BG, fg=t.MUTED).pack(anchor="w", padx=12, pady=(10, 4))
        self.list = tk.Listbox(self.win, bg=t.CODE, fg=t.TEXT, selectbackground=t.RED, relief="flat",
                               highlightthickness=0, font=(t.UI, 10), activestyle="none", height=1)
        self.list.pack(fill="both", expand=True, padx=12)
        self.list.bind("<<ListboxSelect>>", self.describe)
        self.info = tk.Label(self.win, text="", bg=t.BG, fg=t.TEXT, wraplength=510, justify="left")
        self.info.pack(anchor="w", padx=12, pady=6)
        tk.Label(self.win, text="Or type any other model name:", bg=t.BG, fg=t.MUTED).pack(anchor="w", padx=12)
        self.custom = t.entry(self.win)
        self.custom.pack(fill="x", padx=12, ipady=3)
        row = tk.Frame(self.win, bg=t.BG)
        row.pack(fill="x", padx=12, pady=10)
        t.Button(row, "Use model", self.use, bg=t.RED, hover="#e02e3a").pack(side="right")
        t.Button(row, "Download", self.download).pack(side="right", padx=8)
        self.names, self.descriptions = [], []
        self.fill([])
        self.refresh()

    def alive(self):
        return bool(self.win.winfo_exists())

    def later(self, fn, *args):
        """Run fn on the UI thread, if this window still exists."""
        self.app.events.put(("call", lambda: self.alive() and fn(*args)))

    def refresh(self):
        cfg = dict(self.app.cfg)

        def work():
            try:
                self.later(self.fill, llm.list_models(cfg))
            except Exception as exc:  # show it instead of failing silently
                self.later(self.say, str(exc))
        threading.Thread(target=work, daemon=True).start()

    def say(self, text):
        self.info.config(text=text)

    def fill(self, installed):
        self.list.delete(0, "end")
        self.names, self.descriptions = [], []
        listed = set()
        if self.app.cfg["backend"] == "ollama":
            for name, size, need, vision, text in catalog.MODELS:
                have = name in installed or f"{name}:latest" in installed
                listed.update({name, f"{name}:latest"})
                tags = [f"{size} GB", catalog.fit_label(need, self.vram)] + (["vision"] if vision else [])
                self.add(name, f"{'●' if have else '○'}  {name}   {' · '.join(tags)}", text)
        for name in installed:
            if name not in listed:
                self.add(name, f"●  {name}", "Installed on your server.")

    def add(self, name, line, description):
        self.names.append(name)
        self.descriptions.append(description)
        self.list.insert("end", line)

    def describe(self, _):
        if self.list.curselection():
            self.say(self.descriptions[self.list.curselection()[0]])

    def selected(self):
        typed = self.custom.get().strip()
        picked = self.list.curselection()
        return typed or (self.names[picked[0]] if picked else "")

    def use(self):
        if self.selected():
            self.app.apply_settings({"model": self.selected()})
            self.say(f"Active model: {self.app.cfg['model']}")

    def download(self):
        name = self.selected()
        if not name or self.busy:
            return
        if self.app.cfg["backend"] != "ollama":
            self.say("Downloading only works with Ollama.")
            return
        self.busy = True
        cfg = dict(self.app.cfg)

        def done(message):
            self.busy = False
            self.say(message)
            self.refresh()

        def work():
            try:
                for status, percent in llm.pull_model(cfg, name, lambda: self.app.closing):
                    self.later(self.say, f"{name}: {status}" + ("" if percent is None else f" {percent}%"))
                self.later(done, f"{name} is ready. Click 'Use model'.")
            except Exception as exc:
                self.later(done, str(exc))
        threading.Thread(target=work, daemon=True).start()
