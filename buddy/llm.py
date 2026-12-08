"""Talk to Ollama (local or on your network) or any OpenAI-compatible API."""
import json
import urllib.error
import urllib.request


class LLMError(Exception):
    pass


def _request(url, payload=None, api_key="", timeout=300):
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    data = None if payload is None else json.dumps(payload).encode()
    try:
        return urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=timeout)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")[:300]
        raise LLMError(f"Server returned error {exc.code}: {body}") from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise LLMError(f"Cannot reach {url}. Is the server running? ({exc})") from exc


def _base(cfg):
    key = "ollama_url" if cfg["backend"] == "ollama" else "openai_url"
    return cfg[key].rstrip("/")


def list_models(cfg):
    if cfg["backend"] == "ollama":
        with _request(_base(cfg) + "/api/tags", timeout=10) as r:
            return [m["name"] for m in json.load(r).get("models", [])]
    with _request(_base(cfg) + "/models", api_key=cfg["api_key"], timeout=10) as r:
        return [m["id"] for m in json.load(r).get("data", [])]


def pull_model(cfg, name, cancelled=lambda: False):
    """Download a model through Ollama. Yields (status, percent or None)."""
    with _request(_base(cfg) + "/api/pull", {"model": name, "stream": True}) as r:
        for line in r:
            if cancelled():
                return
            if not line.strip():
                continue
            item = json.loads(line)
            if "error" in item:
                raise LLMError(item["error"])
            total, done = item.get("total"), item.get("completed", 0)
            yield item.get("status", ""), int(done * 100 / total) if total else None


def chat(cfg, messages, image_b64=None, cancelled=lambda: False):
    """Stream the reply. messages = [{"role", "content"}]; the image belongs to the last one."""
    model = (cfg.get("vision_model") or cfg["model"]) if image_b64 else cfg["model"]
    messages = [dict(m) for m in messages]
    try:
        if cfg["backend"] == "ollama":
            yield from _chat_ollama(cfg, model, messages, image_b64, cancelled)
        else:
            yield from _chat_openai(cfg, model, messages, image_b64, cancelled)
    except (OSError, ValueError) as exc:
        raise LLMError(f"Connection lost: {exc}") from exc


def _chat_ollama(cfg, model, messages, image_b64, cancelled):
    if image_b64:
        messages[-1]["images"] = [image_b64]
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "think": False,          # faster: skip long reasoning
        "keep_alive": "30m",     # keep the model loaded
        "options": {"num_ctx": int(cfg["context"]), "temperature": 0.2},
    }
    with _request(_base(cfg) + "/api/chat", payload) as r:
        for line in r:
            if cancelled():
                return
            if not line.strip():
                continue
            item = json.loads(line)
            if "error" in item:
                raise LLMError(item["error"])
            text = item.get("message", {}).get("content", "")
            if text:
                yield text


def _chat_openai(cfg, model, messages, image_b64, cancelled):
    if image_b64:
        messages[-1]["content"] = [
            {"type": "text", "text": messages[-1]["content"]},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + image_b64}},
        ]
    payload = {"model": model, "messages": messages, "stream": True, "temperature": 0.2}
    with _request(_base(cfg) + "/chat/completions", payload, cfg["api_key"]) as r:
        for raw in r:
            if cancelled():
                return
            line = raw.decode(errors="replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                return
            item = json.loads(data)
            if "error" in item:
                raise LLMError(str(item["error"]))
            choices = item.get("choices") or [{}]
            text = choices[0].get("delta", {}).get("content")
            if text:
                yield text
