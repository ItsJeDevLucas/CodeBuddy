"""Scrolling chat transcript with code blocks and copy links."""
import re
import tkinter as tk

from . import theme as t
from .highlight import COLORS, tokens

INLINE = re.compile(r"(\*\*[^*\n]+\*\*|`[^`\n]+`)")


def blocks(text):
    """Split markdown into (is_code, content) parts."""
    parts = re.split(r"^[ \t]*```[^\n]*\n?", text, flags=re.M)
    return [(i % 2 == 1, part) for i, part in enumerate(parts) if part.strip()]


class ChatView(tk.Frame):
    def __init__(self, master):
        super().__init__(master, bg=t.BG)
        self.text = tk.Text(self, bg=t.BG, fg=t.TEXT, relief="flat", wrap="word", font=(t.UI, 10),
                            padx=16, pady=10, highlightthickness=0, spacing2=2, spacing3=4, height=1, width=1)
        bar = tk.Scrollbar(self, command=self.text.yview, width=10, relief="flat", bd=0,
                           bg=t.LINE, troughcolor=t.BG, activebackground=t.MUTED)
        def scrolled(first, last):
            bar.set(first, last)
            if float(first) <= 0 and float(last) >= 1:
                bar.place_forget()  # nothing to scroll
            else:
                bar.place(relx=1, rely=0, relheight=1, anchor="ne")

        self.text.config(yscrollcommand=scrolled, state="disabled")
        self.text.pack(fill="both", expand=True)
        tag = self.text.tag_config
        tag("you", foreground=t.MUTED, font=(t.UI, 8, "bold"), spacing1=10)
        tag("cb", foreground=t.RED, font=(t.UI, 8, "bold"), spacing1=10)
        tag("question", background=t.CARD, lmargin1=12, lmargin2=12, rmargin=12, spacing1=6, spacing3=8)
        tag("code", background=t.CODE, font=(t.MONO, 9), lmargin1=10, lmargin2=10, wrap="char")
        tag("inline", background=t.CODE, font=(t.MONO, 9))
        tag("bold", font=(t.UI, 10, "bold"))
        tag("error", foreground=t.RED)
        tag("muted", foreground=t.MUTED)
        for kind, colour in COLORS.items():
            tag("hl_" + kind, foreground=colour)
        self.links = 0
        self.build_welcome()

    def build_welcome(self):
        self.welcome = tk.Frame(self, bg=t.BG)
        middle = tk.Frame(self.welcome, bg=t.BG)
        middle.place(relx=0.5, rely=0.45, anchor="center", relwidth=0.88)
        badge = tk.Canvas(middle, width=t.px(72), height=t.px(72), bg=t.BG, highlightthickness=0)
        badge.pack()
        t.logo(badge, t.px(72))
        tk.Label(middle, text="What are we building?", bg=t.BG, fg=t.TEXT,
                 font=(t.UI, 15, "bold")).pack(pady=(10, 2))
        tk.Label(middle, text="Ask a question, or copy code and pick an action below.", bg=t.BG,
                 fg=t.MUTED, font=(t.UI, 9), wraplength=t.px(320)).pack()
        self.notice = tk.Frame(middle, bg=t.BG)
        self.notice.pack(fill="x", pady=(18, 0))

    def set_notice(self, message=None, button=None, command=None):
        """A card on the welcome screen telling what still needs to happen."""
        for child in self.notice.winfo_children():
            child.destroy()
        if not message:
            tk.Frame(self.notice, bg=t.BG, height=1).pack()
            return
        card = t.Card(self.notice, border=t.RED)
        card.pack(fill="x")
        tk.Label(card.body, text=message, bg=t.CARD, fg=t.TEXT, font=(t.UI, 9),
                 wraplength=t.px(300)).pack()
        if button:
            t.Button(card.body, button, command, bg=t.RED, hover=t.RED_HOVER).pack(pady=(8, 0))

    def render(self, history, streaming=None, error=None):
        """history: dicts with role, content and optional label."""
        box = self.text
        box.config(state="normal")
        box.delete("1.0", "end")
        for name in box.tag_names():
            if name.startswith("copy"):
                box.tag_delete(name)
        if not history and streaming is None and not error:
            self.welcome.place(relx=0, rely=0, relwidth=1, relheight=1)
        else:
            self.welcome.place_forget()
        for message in history:
            if message["role"] == "user":
                box.insert("end", "YOU\n", "you")
                box.insert("end", message.get("label", message["content"]).strip() + "\n", "question")
            else:
                self._answer(message["content"])
        if streaming is not None:
            box.insert("end", "CODE BUDDY\n", "cb")
            box.insert("end", streaming or "thinking…")
        if error:
            box.insert("end", "\n" + error, "error")
        box.config(state="disabled")
        box.see("end")

    def append(self, chunk, first):
        box = self.text
        box.config(state="normal")
        if first:  # replace the "thinking…" placeholder
            box.delete("end-1c-9c", "end-1c")
        box.insert("end", chunk)
        box.config(state="disabled")
        box.see("end")

    def _answer(self, content):
        box = self.text
        box.insert("end", "CODE BUDDY\n", "cb")
        for is_code, part in blocks(content):
            if is_code:
                self._copy_link(part.rstrip("\n"))
                for piece, kind in tokens(part.rstrip("\n") + "\n"):
                    box.insert("end", piece, ("code", "hl_" + kind) if kind else "code")
                continue
            for piece in INLINE.split(part.strip("\n")):
                if piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
                    box.insert("end", piece[2:-2], "bold")
                elif piece.startswith("`") and piece.endswith("`") and len(piece) > 2:
                    box.insert("end", piece[1:-1], "inline")
                else:
                    box.insert("end", piece)
            box.insert("end", "\n")

    def _copy_link(self, code):
        self.links += 1
        name = f"copy{self.links}"
        box = self.text

        def copy(_):
            self.clipboard_clear()
            self.clipboard_append(code)
            start = box.tag_ranges(name)[0]
            box.config(state="normal")
            box.delete(start, f"{start} lineend")
            box.insert(start, "copied ✓", name)
            box.config(state="disabled")

        box.tag_config(name, foreground=t.MUTED, font=(t.UI, 8), justify="right")
        box.tag_bind(name, "<Button-1>", copy)
        box.tag_bind(name, "<Enter>", lambda e: box.config(cursor="hand2"))
        box.tag_bind(name, "<Leave>", lambda e: box.config(cursor="xterm"))
        box.insert("end", "copy ⧉\n", name)
