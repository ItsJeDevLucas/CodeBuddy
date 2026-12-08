"""Find and start a local Ollama installation."""
import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

DOWNLOAD_URL = "https://ollama.com/download"


def is_local(url):
    return urlparse(url).hostname in ("127.0.0.1", "localhost", "::1")


def find():
    """Path to the ollama executable, or None if it is not installed."""
    found = shutil.which("ollama")
    if found:
        return found
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidate = Path(local) / "Programs" / "Ollama" / "ollama.exe"
        if candidate.is_file():
            return str(candidate)
    return None


def start(executable):
    """Start 'ollama serve' in the background, without a console window."""
    subprocess.Popen([executable, "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def advice(cfg):
    """What to offer when the server cannot be reached: (message, button text or None, action)."""
    if cfg["backend"] != "ollama" or not is_local(cfg["ollama_url"]):
        return "Cannot reach your model server. Check the address in settings.", None, None
    if find():
        return "Ollama is installed but not running.", "Start Ollama", "start"
    return "Ollama is not installed yet. It runs the models on your PC.", "Get Ollama", "get"
