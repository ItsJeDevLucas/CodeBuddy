"""Settings, stored as JSON in %APPDATA%\\CodeBuddy."""
import json
import os
import secrets
from pathlib import Path

DEFAULTS = {
    "backend": "ollama",          # "ollama" or "openai" (any OpenAI-compatible server)
    "ollama_url": "http://127.0.0.1:11434",
    "openai_url": "http://127.0.0.1:1234/v1",
    "api_key": "",
    "model": "gemma4:12b",
    "vision_model": "",           # empty = same as model
    "mode": "hints",              # "hints" or "solution"
    "context": 8192,
    "project_dir": "",
    "watch_files": False,
    "screen_interval": 45,
    "bridge_port": 8765,
    "token": "",
    "geometry": "",               # remembered window size and position
}


def config_dir() -> Path:
    base = os.environ.get("CODEBUDDY_HOME")
    if base:
        return Path(base)
    return Path(os.environ.get("APPDATA") or Path.home() / ".config") / "CodeBuddy"


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        data = json.loads((config_dir() / "config.json").read_text(encoding="utf-8"))
        cfg.update({k: v for k, v in data.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
    except FileNotFoundError:
        pass
    except (OSError, ValueError, AttributeError) as exc:
        print(f"Could not read settings, using defaults: {exc}")
    if cfg["mode"] not in ("hints", "solution"):
        cfg["mode"] = "solution" if cfg["mode"] == "oplossing" else "hints"
    if not cfg["token"]:
        cfg["token"] = secrets.token_hex(24)
        save(cfg)
    return cfg


def save(cfg: dict) -> None:
    config_dir().mkdir(parents=True, exist_ok=True)
    (config_dir() / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
