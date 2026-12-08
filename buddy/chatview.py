"""Scrolling chat transcript with code blocks and copy links."""
import re
import tkinter as tk

from . import theme as t

INLINE = re.compile(r"(\*\*[^*\n]+\*\*|`[^`\n]+`)")


def blocks(text):
    """Split markdown into (is_code, content) parts."""
    parts = re.split(r"^[ \t]*```[^\n]*\n?", text, flags=re.M)
    return [(i % 2 == 1, part) for i, part in enumerate(parts) if part.strip()]


class ChatView(tk.Frame):
    def __init__(self, master):
        super().__init__(master, bg=t.BG)
        self.text = tk.Text(self, bg=t.BG, fg=t.TEXT, relief="flat", wrap="word", font=(t.UI, 10),
                            padx=12, pady=8, highlightthickness=0, spacing3=2, height=1, width=1)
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
        tag("question", background=t.PANEL, lmargin1=8, lmargin2=8, rmargin=8)
        tag("code", background=t.CODE, font=(t.MONO, 9), lmargin1=10, lmargin2=10, wrap="char")
        tag("inline", background=t.CODE, font=(t.MONO, 9))
        tag("bold", font=(t.UI, 10, "bold"))
        tag("error", foreground=t.RED)
        tag("muted", foreground=t.MUTED)
        self.links = 0

    def render(self, history, streaming=None, error=None):
        """history: dicts with role, content and optional label."""
        box = self.text
        box.config(state="normal")
        box.delete("1.0", "end")
        for name in box.tag_names():
            if name.startswith("copy"):
                box.tag_delete(name)
        if not history and streaming is None:
            box.insert("end", "Ask me anything about your code.\n\n", "bold")
            box.insert("end", "Enter sends, Shift+Enter adds a line.\nTurn on Files or Screen and "
                              "I will look along while you work.", "muted")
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
                box.insert("end", part.rstrip("\n") + "\n", "code")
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

        box.tag_config(name, foreground=t.MUTED, font=(t.UI, 8), justify="right")
        box.tag_bind(name, "<Button-1>", copy)
        box.tag_bind(name, "<Enter>", lambda e: box.config(cursor="hand2"))
        box.tag_bind(name, "<Leave>", lambda e: box.config(cursor="xterm"))
        box.insert("end", "copy ⧉\n", name)
