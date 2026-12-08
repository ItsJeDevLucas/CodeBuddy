"""The floating Code Buddy."""
import base64
import queue
import re
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox

from . import bridge, config, dialogs, llm, ollama, prompts, screen, winapi
from . import theme as t
from .chatview import ChatView
from .watcher import Watcher

BUBBLE = 64  # at 100% display scaling


def run_bg(fn):
    threading.Thread(target=fn, daemon=True).start()


class App:
    def __init__(self, root):
        self.root = root
        t.init(root)
        self.recheck_job = None
        self.bubble_size = t.px(BUBBLE)
        self.cfg = config.load()
        self.events = queue.Queue()   # threads talk to the UI only through this
        self.history = []
        self.generation = 0
        self.busy = False
        self.quiet = False
        self.pending = None
        self.answer = ""
        self.watcher = None
        self.polling = False
        self.watch_screen = False     # never restored: always an explicit choice
        self.last_sample = None
        self.screen_job = None
        self.library = None
        self.closing = False
        self.build()
        self.build_bubble()
        self.apply_watchers()
        try:
            self.server = bridge.start(self.cfg["bridge_port"], self.cfg["token"],
                                       lambda data: self.events.put(("editor", data)))
        except OSError as exc:
            self.server = None
            self.set_status(f"Editor link not started (already running?): {exc}")
        self.root.after(30, self.pump)
        self.root.after(2000, self.poll_files)
        winapi.global_hotkey(lambda: self.events.put(("hotkey", None)))
        self.check_connection()

    # ---------- layout ----------
    def build(self):
        root = self.root
        root.title("Code Buddy")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=t.LINE)
        root.geometry(self.start_geometry())
        body = tk.Frame(root, bg=t.BG)
        body.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Frame(body, bg=t.RED, height=2).pack(fill="x")

        head = tk.Frame(body, bg=t.PANEL)
        head.pack(fill="x")
        mark = tk.Canvas(head, width=t.px(38), height=t.px(38), bg=t.PANEL, highlightthickness=0, cursor="hand2")
        t.logo(mark, t.px(38))
        mark.pack(side="left", padx=(12, 10), pady=10)
        mark.bind("<Button-1>", lambda e: self.collapse())
        titles = tk.Frame(head, bg=t.PANEL)
        titles.pack(side="left")
        name = tk.Label(titles, text="Code Buddy", bg=t.PANEL, fg=t.TEXT, font=(t.UI, 10, "bold"))
        name.pack(anchor="w")
        info = tk.Frame(titles, bg=t.PANEL)
        info.pack(anchor="w")
        self.dot = tk.Label(info, text="●", bg=t.PANEL, fg=t.MUTED, font=(t.UI, 7), padx=0)
        self.dot.pack(side="left")
        self.model_label = tk.Label(info, text=self.cfg["model"], bg=t.PANEL, fg=t.MUTED, font=(t.UI, 8))
        self.model_label.pack(side="left")
        for text, command in [("✕", self.quit), ("—", self.collapse), ("⚙", lambda: dialogs.settings(self)),
                              ("Models", self.open_library)]:
            t.Button(head, text, command, bg=t.PANEL, padx=9).pack(side="right", padx=(0, 4))
        for widget in (head, titles, name, info, self.dot, self.model_label):
            self.draggable(widget, root)

        tools = tk.Frame(body, bg=t.BG)
        tools.pack(fill="x", padx=10, pady=(8, 2))
        self.hint_button = t.Button(tools, "Hints", lambda: self.set_mode("hints"))
        self.solve_button = t.Button(tools, "Solution", lambda: self.set_mode("solution"))
        self.hint_button.pack(side="left")
        self.solve_button.pack(side="left")
        t.Button(tools, "New chat", self.new_chat, bg=t.BG, fg=t.MUTED).pack(side="right")
        self.screen_button = t.Button(tools, "Screen", self.toggle_screen)
        self.screen_button.pack(side="right", padx=4)
        self.files_button = t.Button(tools, "Files", self.toggle_files)
        self.files_button.pack(side="right")

        # bottom parts are packed first so they never get squeezed out
        foot = tk.Frame(body, bg=t.BG)
        foot.pack(side="bottom", fill="x", padx=10, pady=(2, 4))
        grip = tk.Label(foot, text="◢", bg=t.BG, fg=t.MUTED, cursor="bottom_right_corner")
        grip.pack(side="right")
        grip.bind("<B1-Motion>", self.resize)
        self.status = tk.Label(foot, text="", bg=t.BG, fg=t.MUTED, font=(t.UI, 8), anchor="w")
        self.status.pack(side="left", fill="x", expand=True)

        composer = tk.Frame(body, bg=t.CODE, highlightthickness=1, highlightbackground=t.LINE,
                            highlightcolor=t.RED)
        composer.pack(side="bottom", fill="x", padx=10, pady=4)
        actions = tk.Frame(body, bg=t.BG)
        actions.pack(side="bottom", fill="x", padx=10)
        for action in prompts.ACTIONS:
            t.Button(actions, action, lambda a=action: self.quick_action(a), fg=t.MUTED,
                     font=(t.UI, 8)).pack(side="left", padx=(0, 4))
        self.send_button = t.Button(composer, "Send", self.send_or_stop, bg=t.RED, hover=t.RED_HOVER)
        self.send_button.pack(side="right", anchor="s", padx=6, pady=6)
        self.input = tk.Text(composer, height=3, width=1, bg=t.CODE, fg=t.TEXT, insertbackground=t.TEXT,
                             relief="flat", wrap="word", font=(t.UI, 10), padx=8, pady=6,
                             highlightthickness=0, undo=True)
        self.input.pack(side="left", fill="x", expand=True)
        self.input.bind("<Return>", self.on_return)
        self.input.bind("<Button-1>", lambda e: self.input.focus_force())
        self.input.bind("<FocusIn>", lambda e: composer.config(highlightbackground=t.RED))
        self.input.bind("<FocusOut>", lambda e: composer.config(highlightbackground=t.LINE))
        root.bind("<Escape>", lambda e: self.collapse())

        self.chat = ChatView(body)
        self.chat.pack(fill="both", expand=True, pady=(4, 0))
        self.chat.render(self.history)
        self.paint_toggles()
        root.update_idletasks()
        screen.hide_from_capture(root.winfo_id())
        winapi.round_corners(root.winfo_id())

    def start_geometry(self):
        """Last size and position, as long as it is still on a connected monitor."""
        left, top, right, bottom = winapi.desktop_bounds(self.root)
        match = re.fullmatch(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", self.cfg["geometry"])
        if match:
            width, height, x, y = map(int, match.groups())
            if left - width + 80 < x < right - 80 and top <= y < bottom - 60:
                return f"{max(t.px(380), width)}x{max(t.px(420), height)}+{x}+{y}"
        return f"{t.px(440)}x{t.px(640)}+{max(0, self.root.winfo_screenwidth() - t.px(470))}+{t.px(50)}"

    def check_connection(self):
        """Green dot: server reachable and model available. Red: not."""
        cfg = dict(self.cfg)

        def work():
            try:
                names = llm.list_models(cfg)
                if cfg["model"] in names or f"{cfg['model']}:latest" in names:
                    result = None
                else:
                    result = (f"The model {cfg['model']} is not on your server yet.", "Choose a model", "library")
            except llm.LLMError:
                result = ollama.advice(cfg)
            self.events.put(("connection", result))
        run_bg(work)

    def on_connection(self, problem):
        if self.recheck_job:
            self.root.after_cancel(self.recheck_job)
            self.recheck_job = None
        self.dot.config(fg=t.RED if problem else t.GREEN)
        if problem:
            message, button, action = problem
            self.chat.set_notice(message, button, lambda: self.fix_server(action))
            self.recheck_job = self.root.after(4000, self.check_connection)
        else:
            self.chat.set_notice()
        if not self.busy:
            ready = "Ready · Ctrl+Alt+Space shows or hides me" if winapi.WINDOWS else "Ready"
            self.set_status(problem[0] if problem else ready)

    def fix_server(self, action):
        if action == "library":
            self.open_library()
        elif action == "get":
            webbrowser.open(ollama.DOWNLOAD_URL)
            self.set_status("Install Ollama; I will notice when it is ready.")
        elif action == "start":
            try:
                ollama.start(ollama.find())
                self.set_status("Starting Ollama…")
            except (OSError, TypeError) as exc:
                self.set_status(f"Could not start Ollama: {exc}")
            self.root.after(2000, self.check_connection)

    def on_hotkey(self, _):
        if self.collapsed():
            self.expand()
            self.input.focus_force()
        else:
            self.collapse()

    def quick_action(self, action):
        """Run an action on whatever is in the input box, or else on the clipboard."""
        code = self.input.get("1.0", "end").strip()
        if code:
            self.input.delete("1.0", "end")
        else:
            try:
                code = self.root.clipboard_get().strip()
            except tk.TclError:
                code = ""
        if not code:
            self.set_status("Copy some code first, then press the button.")
            return
        lines = code.count("\n") + 1
        self.add_question(prompts.for_action(action, code), f"{action} · {lines} line{'s' if lines > 1 else ''}")

    def build_bubble(self):
        bubble = self.bubble = tk.Toplevel(self.root)
        bubble.withdraw()
        bubble.overrideredirect(True)
        bubble.attributes("-topmost", True)
        bubble.configure(bg=t.KEY)
        if sys.platform == "win32":
            bubble.attributes("-transparentcolor", t.KEY)
        self.badge = tk.Canvas(bubble, width=self.bubble_size, height=self.bubble_size, bg=t.KEY, highlightthickness=0,
                               cursor="hand2")
        self.badge.pack()
        t.logo(self.badge, self.bubble_size)
        self.draggable(self.badge, bubble, on_click=self.expand)
        menu = tk.Menu(bubble, tearoff=0)
        menu.add_command(label="Open", command=self.expand)
        menu.add_command(label="Quit", command=self.quit)
        self.badge.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
        bubble.update_idletasks()
        screen.hide_from_capture(bubble.winfo_id())

    def draggable(self, widget, target, on_click=None):
        """Drag a frameless window across all monitors; a click without movement calls on_click."""
        state = {}

        def press(e):
            state.update(x=e.x_root, y=e.y_root, wx=target.winfo_x(), wy=target.winfo_y(), moved=False)

        def move(e):
            dx, dy = e.x_root - state["x"], e.y_root - state["y"]
            state["moved"] = state["moved"] or abs(dx) + abs(dy) > 5
            if state["moved"]:
                target.geometry(f"+{state['wx'] + dx}+{state['wy'] + dy}")

        def release(_):
            if on_click and not state.get("moved"):
                on_click()

        widget.bind("<ButtonPress-1>", press)
        widget.bind("<B1-Motion>", move)
        widget.bind("<ButtonRelease-1>", release)

    def resize(self, e):
        width = max(t.px(380), e.x_root - self.root.winfo_rootx())
        height = max(t.px(420), e.y_root - self.root.winfo_rooty())
        self.root.geometry(f"{width}x{height}")

    def collapse(self):
        x = self.root.winfo_x() + self.root.winfo_width() - self.bubble_size
        self.bubble.geometry(f"+{x}+{self.root.winfo_y()}")
        self.root.withdraw()
        self.bubble.deiconify()
        self.bubble.lift()

    def expand(self):
        x = self.bubble.winfo_x() - self.root.winfo_width() + self.bubble_size
        self.root.geometry(f"+{x}+{self.bubble.winfo_y()}")
        self.bubble.withdraw()
        t.logo(self.badge, self.bubble_size)
        self.root.deiconify()
        self.root.overrideredirect(True)
        self.root.lift()

    def collapsed(self):
        return self.root.state() == "withdrawn"

    def quit(self):
        if not self.collapsed():
            self.cfg["geometry"] = self.root.winfo_geometry()
            config.save(self.cfg)
        self.closing = True
        self.generation += 1
        if self.server:
            self.server.shutdown()
        self.root.destroy()

    # ---------- settings and toggles ----------
    def apply_settings(self, values):
        self.cfg.update(values)
        config.save(self.cfg)
        self.model_label.config(text=self.cfg["model"])
        self.apply_watchers()
        if {"model", "backend", "ollama_url", "openai_url", "api_key"} & values.keys():
            self.check_connection()

    def open_library(self):
        if self.library and self.library.alive():
            self.library.win.lift()
            self.library.refresh()
        else:
            self.library = dialogs.Library(self)

    def paint_toggles(self):
        def paint(button, on):
            button.paint(t.RED if on else t.CARD, t.RED_HOVER if on else t.LINE, t.TEXT if on else t.MUTED)

        paint(self.hint_button, self.cfg["mode"] == "hints")
        paint(self.solve_button, self.cfg["mode"] == "solution")
        paint(self.files_button, bool(self.cfg["watch_files"]))
        paint(self.screen_button, self.watch_screen)

    def set_status(self, text):
        self.status.config(text=text)

    def set_mode(self, mode):
        if mode == self.cfg["mode"]:
            return
        self.apply_settings({"mode": mode})
        self.paint_toggles()
        # answer the last question again in the new style
        if self.history and not self.quiet:
            if self.history[-1]["role"] == "assistant":
                self.history.pop()
            self.generate()

    def toggle_files(self):
        if self.cfg["watch_files"]:
            self.apply_settings({"watch_files": False})
        else:
            folder = filedialog.askdirectory(parent=self.root, title="Which project folder?",
                                             initialdir=self.cfg["project_dir"] or None)
            if not folder:
                return
            self.watcher = None
            self.apply_settings({"project_dir": folder, "watch_files": True})
            self.set_status(f"Watching {folder}")
        self.paint_toggles()

    def toggle_screen(self):
        if not self.watch_screen:
            if not screen.SUPPORTED:
                self.set_status("Screen watching is only available on Windows.")
                return
            url = self.cfg["ollama_url" if self.cfg["backend"] == "ollama" else "openai_url"]
            if not messagebox.askyesno(
                    "Screen watching",
                    f"Every {self.cfg['screen_interval']} seconds a picture of the monitor Code Buddy is on "
                    f"will be sent to:\n{url}\n\nEverything visible is included. Turn on?", parent=self.root):
                return
        self.watch_screen = not self.watch_screen
        self.last_sample = None
        self.apply_watchers()
        self.paint_toggles()

    def apply_watchers(self):
        if self.cfg["watch_files"] and self.cfg["project_dir"]:
            if self.watcher is None:
                self.watcher = Watcher(self.cfg["project_dir"])
        else:
            self.watcher = None
        if self.screen_job:
            self.root.after_cancel(self.screen_job)
            self.screen_job = None
        if self.watch_screen:
            self.screen_job = self.root.after(self.cfg["screen_interval"] * 1000, self.look_at_screen)

    # ---------- watching ----------
    def poll_files(self):
        watcher = self.watcher
        if watcher and not self.polling and not self.busy:
            self.polling = True

            def work():
                try:
                    self.events.put(("file", watcher.poll()))
                except Exception as exc:
                    print(f"File watching failed: {exc}")
                    self.events.put(("file", None))
            run_bg(work)
        self.root.after(2000, self.poll_files)

    def look_at_screen(self):
        self.screen_job = self.root.after(self.cfg["screen_interval"] * 1000, self.look_at_screen)
        if self.busy or self.input.get("1.0", "end").strip():
            return
        window = self.bubble if self.collapsed() else self.root
        point = (window.winfo_x() + window.winfo_width() // 2, window.winfo_y() + window.winfo_height() // 2)

        def work():
            try:
                width, height, pixels = screen.grab(*point)
                sample, different = screen.changed(self.last_sample, pixels)
                if different:
                    image = base64.b64encode(screen.png(width, height, pixels)).decode()
                    self.events.put(("screen", (sample, image)))
            except OSError as exc:
                self.events.put(("call", lambda: self.set_status(str(exc))))
        run_bg(work)

    # ---------- chat ----------
    def on_return(self, event):
        if event.state & 0x0001:  # Shift: normal new line
            return None
        self.ask()
        return "break"

    def send_or_stop(self):
        if self.busy and not self.quiet:
            self.stop()
        else:
            self.ask()

    def ask(self):
        question = self.input.get("1.0", "end").strip()
        if question:
            self.input.delete("1.0", "end")
            self.add_question(question)

    def add_question(self, content, label=None):
        if self.busy and not self.quiet:
            self.stop()
        message = {"role": "user", "content": content}
        if label:
            message["label"] = label
        self.history.append(message)
        self.generate()

    def new_chat(self):
        self.stop()
        self.history.clear()
        self.chat.render(self.history)
        self.set_status("")

    def stop(self):
        was_visible = self.busy and not self.quiet
        self.generation += 1
        self.busy = False
        self.quiet = False
        if was_visible:
            # keep history in question/answer pairs
            self.history.append({"role": "assistant", "content": (self.answer + "\n(stopped)").strip()})
            self.chat.render(self.history)
        self.send_button.label("Send")
        self.set_status("")

    def generate(self, image=None):
        """Answer the last message in history, or look at a screenshot (quietly)."""
        self.generation += 1
        generation = self.generation
        self.busy = True
        self.quiet = image is not None
        self.answer = ""
        cfg = dict(self.cfg)
        if image:
            source = [{"role": "user", "content": prompts.SCREEN}]
        else:
            source = self.history
            self.chat.render(self.history, streaming="")
            self.send_button.label("Stop")
        messages = [{"role": m["role"], "content": m["content"]}
                    for m in prompts.build_messages(cfg["mode"], source)]
        self.set_status("Looking at your screen…" if image else f"{cfg['model']} is thinking…")

        def work():
            try:
                for text in llm.chat(cfg, messages, image, lambda: generation != self.generation):
                    self.events.put(("chunk", (generation, text)))
                self.events.put(("done", (generation, None)))
            except Exception as exc:
                self.events.put(("done", (generation, str(exc))))
        run_bg(work)

    def pump(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                getattr(self, "on_" + kind)(value)
        except queue.Empty:
            pass
        finally:
            if not self.closing:
                self.root.after(30, self.pump)

    def on_call(self, fn):
        fn()

    def on_chunk(self, value):
        generation, text = value
        if generation != self.generation:
            return
        if not self.quiet:
            self.chat.append(text, first=not self.answer)
        self.answer += text

    def on_done(self, value):
        generation, error = value
        if generation != self.generation:
            return
        quiet, self.busy, self.quiet = self.quiet, False, False
        self.send_button.label("Send")
        self.set_status(error[:90] if error else "")
        if quiet:
            if error or not self.answer.strip() or "NO CODE" in self.answer.upper()[:30]:
                return
            self.history.append({"role": "user", "content": "(I showed you my screen.)", "label": "Screen check"})
        if self.answer:
            self.history.append({"role": "assistant", "content": self.answer})
        elif not quiet:
            question = self.history.pop()  # nothing came back; do not keep an unanswered question
            if "label" not in question and not self.input.get("1.0", "end").strip():
                self.input.insert("1.0", question["content"])  # so you can just send it again
            error = error or "The model returned an empty reply."
        self.chat.render(self.history, error=error)
        if self.collapsed():
            t.logo(self.badge, self.bubble_size, ring=t.RED)

    def on_file(self, result):
        self.polling = False
        if result and self.watcher and not self.busy:
            name, text, line = result
            self.add_question(prompts.for_file(name, text, line), f"Saved {name}")

    def on_editor(self, data):
        if data.get("auto") and self.busy:
            return
        if not data.get("auto") and self.collapsed():
            self.expand()
        self.add_question(prompts.for_editor(data), f"From editor: {data.get('file', '?')}")

    def on_screen(self, value):
        sample, image = value
        if self.watch_screen and not self.busy:
            self.last_sample = sample
            self.generate(image)


def main():
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # crisp text, correct monitor coordinates
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()
