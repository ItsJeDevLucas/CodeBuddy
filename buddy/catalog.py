"""Model library and hardware detection. Sizes are approximate Ollama downloads."""
import subprocess

# name, download GB, recommended VRAM GB, can see images, description
MODELS = [
    ("qwen2.5-coder:1.5b", 1.0, 4, False, "Tiny and fast. Works on PCs without a strong GPU."),
    ("qwen3-vl:4b", 3.3, 6, True, "Small model for screen watching."),
    ("qwen2.5-coder:7b", 4.7, 8, False, "Quick code help for 8 GB cards."),
    ("qwen3.5:9b", 6.6, 10, True, "All-rounder with vision."),
    ("gemma4:12b", 8.0, 12, True, "Recommended for 12 GB: code and vision."),
    ("qwen2.5-coder:14b", 9.0, 12, False, "Code specialist for 12 GB, little headroom."),
    ("devstral-small-2", 15.0, 20, True, "Heavier coding model for big cards."),
    ("qwen3-coder:30b", 19.0, 24, False, "Strong coding model for 24 GB and up."),
]


def detect_vram_gb():
    """VRAM of the largest NVIDIA card, or None if it cannot be determined."""
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
        return round(max(int(x) for x in out.split()) / 1024)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def fit_label(need_gb, vram_gb):
    if vram_gb is None:
        return f"needs ~{need_gb} GB VRAM"
    return "fits your GPU" if need_gb <= vram_gb else "too big, will be slow"
