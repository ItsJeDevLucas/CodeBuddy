"""Watches a project folder by comparing modification times."""
import os
from pathlib import Path

EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".c", ".h", ".cpp", ".hpp", ".cs", ".go", ".rs",
    ".php", ".rb", ".lua", ".html", ".css", ".scss", ".sql", ".sh", ".ps1", ".bat", ".kt", ".swift",
    ".vue", ".svelte",
}
SKIP = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", "target", "bin", "obj"}
MAX_BYTES = 400_000
MAX_FILES = 5000


class Watcher:
    def __init__(self, root):
        self.root = Path(root)
        self.seen = self._scan()
        self.contents = {}

    def _scan(self):
        found = {}
        for folder, dirs, files in os.walk(self.root):
            dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
            for name in files:
                if Path(name).suffix.lower() not in EXTENSIONS:
                    continue
                path = Path(folder) / name
                try:
                    stat = path.stat()
                except OSError:
                    continue
                if stat.st_size <= MAX_BYTES:
                    found[path] = stat.st_mtime_ns
                if len(found) >= MAX_FILES:
                    return found
        return found

    def poll(self):
        """Return (relative name, text, first changed line) for the newest changed file, or None."""
        current = self._scan()
        changed = [p for p, t in current.items() if self.seen.get(p) != t]
        self.seen = current
        if not changed:
            return None
        path = max(changed, key=current.get)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        old = self.contents.get(path)
        self.contents[path] = text
        if old == text:
            return None
        line = None
        if old is not None:
            a, b = old.splitlines(), text.splitlines()
            line = next((i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)) + 1)
        return str(path.relative_to(self.root)), text, line
