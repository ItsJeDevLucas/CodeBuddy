"""Settings and model library windows."""
import threading
import tkinter as tk

from . import catalog, llm, ollama, winapi
from . import theme as t


def window(app, title, size):
    win = tk.Toplevel(app.root, bg=t.BG)
    win.title(title)
    width, height = (t.px(int(v)) for v in size.split("x"))
    win.geometry(f"{width}x{height}+{max(0, app.root.winfo_x() - t.px(60))}+{app.root.winfo_y() + t.px(30)}")
    win.attributes("-topmost", True)
    win.update_idletasks()
    winapi.dark_title_bar(win.winfo_id())
    return win


def settings(app):
    win = window(app, "Code Buddy settings", "540x430")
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

    t.Button(win, "Save", save, bg=t.RED, hover=t.RED_HOVER).grid(row=8, column=1, sticky="e", padx=12, pady=10)
    return win


class Library:
    """Model cards with download progress."""

    def __init__(self, app):
        self.app = app
        self.win = window(app, "Model library", "580x660")
        self.vram = catalog.detect_vram_gb()
        self.installed = []
        self.pulling = None      # name of the model being downloaded
        self.progress = (0, "")
        self.problem = None      # (message, button, action) when the server is unreachable
        self.bar = self.bar_text = None

        top = tk.Frame(self.win, bg=t.BG)
        top.pack(fill="x", padx=18, pady=(16, 8))
        tk.Label(top, text="Models", bg=t.BG, fg=t.TEXT, font=(t.UI, 18, "bold")).pack(anchor="w")
        gpu = f"Your GPU has {self.vram} GB of video memory" if self.vram else "No NVIDIA GPU detected"
        tk.Label(top, text=gpu, bg=t.BG, fg=t.MUTED, font=(t.UI, 9)).pack(anchor="w")
        self.message = tk.Label(self.win, text="", bg=t.BG, fg=t.RED, font=(t.UI, 9), justify="left",
                                wraplength=t.px(530))

        bottom = tk.Frame(self.win, bg=t.BG)
        bottom.pack(side="bottom", fill="x", padx=18, pady=12)
        tk.Label(bottom, text="Other model:", bg=t.BG, fg=t.MUTED).pack(side="left")
        t.Button(bottom, "Download", lambda: self.download(self.custom.get().strip()), bg=t.RED,
                 hover=t.RED_HOVER).pack(side="right")
        self.custom = t.entry(bottom)
        self.custom.pack(side="left", fill="x", expand=True, padx=8, ipady=4)

        self.area = tk.Frame(self.win, bg=t.BG)
        self.area.pack(fill="both", expand=True, padx=(18, 6))
        self.canvas = tk.Canvas(self.area, bg=t.BG, highlightthickness=0, height=1)
        bar = tk.Scrollbar(self.area, command=self.canvas.yview, width=10, bd=0, relief="flat",
                           bg=t.LINE, troughcolor=t.BG)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.config(yscrollcommand=bar.set)
        self.cards = tk.Frame(self.canvas, bg=t.BG)
        inner = self.canvas.create_window(0, 0, window=self.cards, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(inner, width=e.width - 6))
        self.cards.bind("<Configure>", lambda e: self.canvas.config(scrollregion=self.canvas.bbox("all")))
        for event, step in (("<MouseWheel>", None), ("<Button-4>", -2), ("<Button-5>", 2)):
            self.win.bind(event, lambda e, s=step: self.canvas.yview_scroll(
                s if s else (-2 if e.delta > 0 else 2), "units"))
        self.canvas.config(yscrollincrement=t.px(24))
        self.render()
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
                self.later(self.loaded, llm.list_models(cfg), None)
            except llm.LLMError:
                self.later(self.loaded, [], ollama.advice(cfg))
        threading.Thread(target=work, daemon=True).start()

    def loaded(self, installed, problem):
        changed = (installed, problem) != (self.installed, self.problem)
        self.installed, self.problem = installed, problem
        if changed:
            self.render()
        if problem:  # keep looking, so the window updates once the server is up
            self.win.after(3000, self.refresh)

    def say(self, text):
        self.message.config(text=text)
        if text:
            self.message.pack(before=self.area, anchor="w", padx=18, pady=(0, 6))
        else:
            self.message.pack_forget()

    def has(self, name):
        return name in self.installed or f"{name}:latest" in self.installed

    def render(self):
        for child in self.cards.winfo_children():
            child.destroy()
        self.bar = self.bar_text = None
        if self.problem:
            self.problem_card()
        entries = []
        listed = set()
        if self.app.cfg["backend"] == "ollama":
            for name, size, need, vision, text in catalog.MODELS:
                listed.update({name, f"{name}:latest"})
                fits = None if self.vram is None else need <= self.vram
                entries.append((name, f"{size} GB download", need, fits, vision, text))
        for name in self.installed:
            if name not in listed:
                entries.append((name, "", None, None, False, "Installed on your server."))
        for entry in entries:
            self.model_card(*entry)

    def problem_card(self):
        message, button, action = self.problem
        card = t.Card(self.cards, border=t.RED)
        card.pack(fill="x", pady=(0, 10))
        tk.Label(card.body, text=message, bg=t.CARD, fg=t.TEXT, font=(t.UI, 10, "bold"),
                 wraplength=t.px(350), justify="left").pack(side="left")
        if button:
            t.Button(card.body, button, lambda: self.app.fix_server(action), bg=t.RED,
                     hover=t.RED_HOVER).pack(side="right")

    def model_card(self, name, size, need, fits, vision, text):
        active = self.app.cfg["model"] == name
        card = t.Card(self.cards, border=t.RED if active else t.LINE)
        card.pack(fill="x", pady=(0, 8))
        body = card.body
        body.columnconfigure(0, weight=1)
        tk.Label(body, text=name, bg=t.CARD, fg=t.TEXT, font=(t.UI, 11, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(body, text=text, bg=t.CARD, fg=t.MUTED, font=(t.UI, 9), wraplength=t.px(370),
                 justify="left").grid(row=1, column=0, sticky="w")
        tags = tk.Frame(body, bg=t.CARD)
        tags.grid(row=2, column=0, sticky="w", pady=(4, 0))
        facts = [(size, t.MUTED)] if size else []
        if need:
            facts.append((catalog.fit_label(need, self.vram),
                          t.MUTED if fits is None else t.GREEN if fits else t.RED))
        if vision:
            facts.append(("sees your screen", t.MUTED))
        if self.has(name):
            facts.append(("installed", t.GREEN))
        for fact, colour in facts:
            tk.Label(tags, text=fact, bg=t.CARD, fg=colour, font=(t.UI, 8)).pack(side="left", padx=(0, 12))

        if self.pulling == name:
            self.bar = tk.Canvas(body, height=t.px(6), bg=t.LINE, highlightthickness=0)
            self.bar.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 2))
            self.bar_text = tk.Label(body, text="", bg=t.CARD, fg=t.MUTED, font=(t.UI, 8))
            self.bar_text.grid(row=4, column=0, sticky="w")
            self.bar.bind("<Configure>", lambda e: self.show_progress(*self.progress))
            return
        if active and self.has(name):
            label, command, colour, hover = "Active ✓", lambda: None, t.CARD, t.CARD
        elif self.has(name):
            label, command, colour, hover = "Use", lambda: self.use(name), t.LINE, "#3a3a48"
        elif self.problem or self.app.cfg["backend"] != "ollama":
            return
        else:
            label, command, colour, hover = "Download", lambda: self.download(name), t.RED, t.RED_HOVER
        t.Button(body, label, command, bg=colour, hover=hover, width=96).grid(row=0, column=1, rowspan=3, padx=(10, 0))

    def use(self, name):
        self.app.apply_settings({"model": name})
        self.render()

    def show_progress(self, percent, status):
        self.progress = (percent, status)
        if self.bar and self.bar.winfo_exists():
            self.bar.delete("all")
            self.bar.create_rectangle(0, 0, self.bar.winfo_width() * percent / 100, t.px(6), fill=t.RED, width=0)
            self.bar_text.config(text=f"{status}  {percent}%")
        elif self.pulling:  # a typed model name has no card
            self.say(f"Downloading {self.pulling}: {status}  {percent}%")

    def download(self, name):
        if not name:
            return
        if self.pulling:
            self.say(f"Please wait until {self.pulling} has finished downloading.")
            return
        if self.app.cfg["backend"] != "ollama":
            self.say("Downloading only works with Ollama.")
            return
        if self.problem:
            self.say(self.problem[0])
            return
        self.say("")
        self.pulling, self.progress = name, (0, "starting")
        if not any(name == model[0] for model in catalog.MODELS):
            self.say(f"Downloading {name}…")
        self.render()
        cfg = dict(self.app.cfg)

        def done(error):
            self.pulling = None
            self.say(error)
            if not error:
                self.app.apply_settings({"model": name})  # use it right away
            self.render()
            self.refresh()

        def work():
            try:
                for status, percent in llm.pull_model(cfg, name, lambda: self.app.closing):
                    self.later(self.show_progress, self.progress[0] if percent is None else percent, status)
                self.later(done, "")
            except Exception as exc:  # show it instead of failing silently
                self.later(done, str(exc))
        threading.Thread(target=work, daemon=True).start()
