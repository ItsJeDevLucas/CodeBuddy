"""Colours, fonts, smooth rounded widgets and the CB logo (all drawn, no image files)."""
import sys
import tkinter as tk
from tkinter import font as tkfont

BG = "#0d0d11"
PANEL = "#15151b"
CARD = "#1b1b23"
LINE = "#2c2c38"
TEXT = "#f4f4f6"
MUTED = "#9696a6"
RED = "#ff3b4e"
RED_HOVER = "#e62d40"
GREEN = "#43d17c"
CODE = "#09090c"
KEY = "#010203"  # drawn transparent on Windows

UI = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
MONO = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"

_scale = 1.0
_images = {}


def init(root):
    """Follow the Windows display scaling."""
    global _scale
    _scale = max(1.0, root.winfo_fpixels("1i") / 96) if sys.platform == "win32" else 1.0
    _images.clear()


def px(value):
    return int(round(value * _scale))


def _mix(a, b, amount):
    first, second = (int(a[i:i + 2], 16) for i in (1, 3, 5)), (int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(round(x * amount + y * (1 - amount)) for x, y in zip(first, second))


def rounded(master, width, height, radius, fill, back, border=None):
    """Anti-aliased rounded rectangle as a PhotoImage (cached)."""
    key = (str(master.winfo_toplevel()), width, height, radius, fill, back, border)
    if key in _images:
        return _images[key]
    radius = min(radius, width // 2, height // 2)

    def coverage(x, y, inset):
        r = max(0, radius - inset)
        hits = 0
        for sx in (0.17, 0.5, 0.83):
            for sy in (0.17, 0.5, 0.83):
                qx, qy = x + sx, y + sy
                if not (inset <= qx <= width - inset and inset <= qy <= height - inset):
                    continue
                dx = max(inset + r - qx, 0, qx - (width - inset - r))
                dy = max(inset + r - qy, 0, qy - (height - inset - r))
                hits += dx * dx + dy * dy <= r * r
        return hits / 9

    def pixel(x, y):
        outer = coverage(x, y, 0)
        if border is None:
            return _mix(fill, back, outer)
        return _mix(fill, _mix(border, back, outer), coverage(x, y, 1))

    edge = radius + 1
    rows, middle = [], None
    for y in range(height):
        straight = edge <= y < height - edge
        if straight and middle:
            rows.append(middle)
            continue
        left = [pixel(x, y) for x in range(min(edge, width))]
        centre = [pixel(width // 2, y)] * max(0, width - 2 * edge)
        right = [pixel(x, y) for x in range(max(edge, width - edge), width)]
        row = "{" + " ".join(left + centre + right) + "}"
        rows.append(row)
        if straight:
            middle = row
    image = tk.PhotoImage(master=master, width=width, height=height)
    image.put(" ".join(rows))
    _images[key] = image
    return image


def logo(canvas, size, ring=None):
    """Round badge: white C, red B."""
    canvas.delete("all")
    back = canvas.cget("bg")
    canvas.image = rounded(canvas, size, size, size // 2, CARD, back, border=ring or LINE)
    canvas.create_image(0, 0, image=canvas.image, anchor="nw")
    if ring:
        canvas.create_oval(1, 1, size - 2, size - 2, outline=ring, width=2)
    font = (UI, -int(size * 0.42), "bold")
    canvas.create_text(size / 2, size / 2, text="C", fill="#ffffff", font=font, anchor="e")
    canvas.create_text(size / 2, size / 2, text="B", fill=RED, font=font, anchor="w")


class Button(tk.Canvas):
    """Rounded button with hover colour."""

    def __init__(self, master, text, command, bg=CARD, fg=TEXT, hover=LINE, font=(UI, 9), padx=12, pady=6,
                 width=None):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2", bg=master.cget("bg"))
        self.text, self.command = text, command
        self.base, self.hover, self.fg, self.font = bg, hover, fg, font
        self.padx, self.pady, self.fixed = px(padx), px(pady), width and px(width)
        self.over = False
        self.draw()
        self.bind("<Enter>", lambda e: self._set_over(True))
        self.bind("<Leave>", lambda e: self._set_over(False))
        self.bind("<Button-1>", lambda e: self.command())

    def draw(self):
        metrics = tkfont.Font(root=self, font=self.font)
        width = self.fixed or metrics.measure(self.text) + 2 * self.padx
        height = metrics.metrics("linespace") + 2 * self.pady
        self.configure_canvas(width=width, height=height)
        self.delete("all")
        fill = self.hover if self.over else self.base
        back = self.cget("bg")
        self.image = rounded(self, width, height, px(9), back if fill is None else fill, back)
        self.create_image(0, 0, image=self.image, anchor="nw")
        self.create_text(width // 2, height // 2, text=self.text, fill=self.fg, font=self.font)

    def configure_canvas(self, **kw):
        tk.Canvas.configure(self, **kw)

    def _set_over(self, over):
        self.over = over
        self.draw()

    def label(self, text):
        self.text = text
        self.draw()

    def paint(self, bg, hover=None, fg=TEXT):
        self.base, self.hover, self.fg = bg, hover or bg, fg
        self.draw()


class Card(tk.Canvas):
    """Rounded panel; put widgets in .body (their background should be CARD)."""

    def __init__(self, master, border=LINE, fill=CARD, pad=12):
        super().__init__(master, highlightthickness=0, bd=0, bg=master.cget("bg"), height=1, width=1)
        self.border, self.fill, self.pad = border, fill, px(pad)
        self.body = tk.Frame(self, bg=fill)
        self.window = self.create_window(self.pad, self.pad, window=self.body, anchor="nw")
        self.back = None
        self.body.bind("<Configure>", self._layout)
        self.bind("<Configure>", self._layout)

    def _layout(self, _=None):
        width = self.winfo_width()
        height = self.body.winfo_reqheight() + 2 * self.pad
        if width <= 1:
            return
        self.itemconfigure(self.window, width=width - 2 * self.pad)
        if int(float(self.cget("height"))) != height:
            tk.Canvas.configure(self, height=height)
        if self.back:
            self.delete(self.back)
        self.image = rounded(self, width, height, px(12), self.fill, self.cget("bg"), border=self.border)
        self.back = self.create_image(0, 0, image=self.image, anchor="nw")
        self.tag_lower(self.back)


def entry(master, value="", secret=False):
    widget = tk.Entry(master, bg=CODE, fg=TEXT, insertbackground=TEXT, relief="flat", font=(UI, 10),
                      highlightthickness=1, highlightbackground=LINE, highlightcolor=RED,
                      show="•" if secret else "")
    widget.insert(0, value)
    return widget
