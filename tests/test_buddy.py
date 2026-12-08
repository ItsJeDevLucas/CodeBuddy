"""Tests against a fake model server: python -m unittest discover tests"""
import json
import os
import struct
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ["CODEBUDDY_HOME"] = tempfile.mkdtemp()
from buddy import bridge, chatview, config, highlight, llm, ollama, prompts, screen  # noqa: E402
from buddy.watcher import Watcher  # noqa: E402


class Fake(BaseHTTPRequestHandler):
    reply = "Hello"

    def do_GET(self):
        self._send(json.dumps({"models": [{"name": "gemma4:12b"}], "data": [{"id": "local-model"}]}))

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/api/chat":
            half = len(self.reply) // 2
            self._send("".join(json.dumps({"message": {"content": c}}) + "\n"
                               for c in (self.reply[:half], self.reply[half:])))
        elif self.path == "/api/pull":
            self._send('{"status":"downloading","total":10,"completed":5}\n{"status":"success"}\n')
        else:
            self._send('data: {"choices":[{"delta":{"content":"Hello"}}]}\n\ndata: [DONE]\n\n')

    def _send(self, text):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, *args):
        pass


ASK = [{"role": "user", "content": "hi"}]


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.cfg = dict(config.load(), ollama_url=url, openai_url=url + "/v1")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_ollama(self):
        self.assertEqual("".join(llm.chat(self.cfg, ASK)), "Hello")
        self.assertEqual(llm.list_models(self.cfg), ["gemma4:12b"])
        self.assertEqual(list(llm.pull_model(self.cfg, "x"))[0], ("downloading", 50))

    def test_openai(self):
        cfg = dict(self.cfg, backend="openai")
        self.assertEqual("".join(llm.chat(cfg, ASK, "abc")), "Hello")
        self.assertEqual(llm.list_models(cfg), ["local-model"])
        self.assertEqual(ASK[0]["content"], "hi", "caller's messages must not be modified")

    def test_no_server(self):
        with self.assertRaises(llm.LLMError):
            list(llm.chat(dict(self.cfg, ollama_url="http://127.0.0.1:1"), ASK))

    def test_watcher(self):
        root = Path(tempfile.mkdtemp())
        file = root / "a.py"
        file.write_text("a = 1\nb = 2\n")
        watcher = Watcher(root)
        self.assertIsNone(watcher.poll())
        time.sleep(0.05)
        file.write_text("a = 1\nb = 3\n")
        self.assertEqual(watcher.poll()[0], "a.py")
        time.sleep(0.05)
        file.write_text("a = 1\nb = 4\n")
        self.assertEqual(watcher.poll()[2], 2)

    def test_bridge_requires_token(self):
        got = []
        server = bridge.start(0, "secret", got.append)
        url = f"http://127.0.0.1:{server.server_port}/code"

        def post(headers):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, b'{"file":"a"}', headers)) as r:
                    return r.status
            except urllib.error.HTTPError as exc:
                exc.close()
                return exc.code

        self.assertEqual(post({}), 403)
        self.assertEqual(post({"X-Buddy-Token": "secret", "Origin": "http://x"}), 403)
        self.assertEqual(post({"X-Buddy-Token": "secret"}), 204)
        self.assertEqual(got, [{"file": "a"}])
        server.shutdown()
        server.server_close()

    def test_prompts(self):
        self.assertIn("Do NOT give a finished solution", prompts.system_prompt("hints"))
        self.assertIn("SOLUTION MODE", prompts.system_prompt("solution"))
        long = [{"role": "user", "content": "x" * 15000}, {"role": "assistant", "content": "y" * 15000},
                {"role": "user", "content": "newest"}]
        messages = prompts.build_messages("hints", long)
        self.assertEqual([m["role"] for m in messages], ["system", "user"])

    def test_code_blocks(self):
        parts = chatview.blocks("Try:\n```python\nx = 1\n```\nDone")
        self.assertEqual([code for code, _ in parts], [False, True, False])

    def test_highlight(self):
        code = 'x = "# not a comment"  # real\nurl = "http://a"\nreturn 42'
        parts = list(highlight.tokens(code))
        self.assertEqual("".join(text for text, _ in parts), code)
        self.assertEqual([t for t, kind in parts if kind == "comment"], ["# real"])
        self.assertIn(("return", "keyword"), parts)

    def test_ollama_advice(self):
        cfg = dict(config.DEFAULTS)
        original = ollama.find
        try:
            ollama.find = lambda: None
            self.assertEqual(ollama.advice(cfg)[2], "get")
            ollama.find = lambda: "ollama"
            self.assertEqual(ollama.advice(cfg)[2], "start")
            self.assertIsNone(ollama.advice(dict(cfg, ollama_url="http://192.168.1.5:11434"))[2])
        finally:
            ollama.find = original

    def test_png(self):
        data = screen.png(2, 1, bytes([1, 2, 3, 0, 4, 5, 6, 0]))
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        length = struct.unpack(">I", data[33:37])[0]
        self.assertEqual(zlib.decompress(data[41:41 + length]), bytes([0, 3, 2, 1, 6, 5, 4]))

    @unittest.skipUnless(screen.SUPPORTED, "Windows only")
    def test_grab(self):
        try:
            width, height, pixels = screen.grab(0, 0, max_width=320)
        except OSError as exc:
            self.skipTest(f"no desktop available: {exc}")
        self.assertEqual(len(pixels), width * height * 4)


if __name__ == "__main__":
    unittest.main()
