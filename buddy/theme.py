"""Colours, fonts, widgets and the CB logo."""
import sys
import tkinter as tk

BG = "#0e0e11"
PANEL = "#17171c"
LINE = "#2a2a33"
TEXT = "#f4f4f5"
MUTED = "#8b8b97"
RED = "#ff3b47"
CODE = "#08080a"
KEY = "#010203"  # drawn transparent on Windows

UI = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
MONO = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"


def logo(canvas, size, ring=None):
    """Round badge: white C, red B."""
    canvas.delete("all")
    pad = 2
    canvas.create_oval(pad, pad, size - pad, size - pad, fill=PANEL, outline=ring or LINE,
                       width=3 if ring else 1)
    font = (UI, -int(size * 0.44), "bold")
    canvas.create_text(size / 2 + 1, size / 2, text="C", fill="#ffffff", font=font, anchor="e")
    canvas.create_text(size / 2 - 1, size / 2, text="B", fill=RED, font=font, anchor="w")


class Button(tk.Label):
    """Flat button with hover colour."""

    def __init__(self, master, text, command, bg=PANEL, fg=TEXT, hover=LINE, **kw):
        kw.setdefault("font", (UI, 9))
        kw.setdefault("padx", 9)
        kw.setdefault("pady", 4)
        super().__init__(master, text=text, bg=bg, fg=fg, cursor="hand2", **kw)
        self.base, self.hover = bg, hover
        self.bind("<Enter>", lambda e: self.config(bg=self.hover))
        self.bind("<Leave>", lambda e: self.config(bg=self.base))
        self.bind("<Button-1>", lambda e: command())

    def paint(self, bg, hover=None, fg=TEXT):
        self.base, self.hover = bg, hover or bg
        self.config(bg=bg, fg=fg)


def entry(master, value="", secret=False):
    widget = tk.Entry(master, bg=CODE, fg=TEXT, insertbackground=TEXT, relief="flat", font=(UI, 10),
                      highlightthickness=1, highlightbackground=LINE, highlightcolor=RED,
                      show="•" if secret else "")
    widget.insert(0, value)
    return widget
