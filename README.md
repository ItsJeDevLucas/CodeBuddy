<p align="center"><img src="assets/logo.svg" width="96" alt="Code Buddy logo"></p>
<h1 align="center">Code Buddy</h1>
<p align="center">A small floating coding companion that runs on your own PC or network.<br>
No account, no cloud required, no Python packages.</p>

<p align="center">
<a href="#quick-start">Quick start</a> ·
<a href="#vs-code">VS Code</a> ·
<a href="#another-pc">Another PC</a> ·
<a href="#privacy">Privacy</a>
</p>

<p align="center"><img src="assets/screenshot.png" width="320" alt="Code Buddy answering a question"></p>

> Early version, built for Windows. Please report what breaks.

## Features
- **Floats on top** of your work. Drag it across monitors, or shrink it to the **CB** bubble.
- **Chat** about your code, with follow-up questions, syntax colours and one-click copy.
- **Quick actions**: copy code, then press Explain, Find bugs or Improve.
- **Hints or Solution**: solve it yourself, or just get the fix.
- **Looks along**: watches a project folder, your screen (opt-in) or VS Code.
- **Your models**: Ollama on this PC or another one, or any OpenAI-compatible API.
- **Model library** with download progress and a VRAM check for NVIDIA cards.
- **Zero pip dependencies**: only Python's standard library.

## Quick start
You need [Python 3.10+](https://www.python.org/downloads/) (keep "tcl/tk" enabled) and [Ollama](https://ollama.com/download) or another model server.

1. Download or clone this repository.
2. Double-click `start.bat` (or run `python -m buddy`).
3. If Ollama is missing or not running, Code Buddy shows a button to get or start it.
4. Click **Models** and press **Download** on a card. It becomes active when finished.

| Your VRAM | Try |
|---|---|
| none / 4 GB | `qwen2.5-coder:1.5b` |
| 8 GB | `qwen2.5-coder:7b` |
| 12 GB | `gemma4:12b` |
| 24 GB+ | `qwen3-coder:30b` |

### Shortcuts
| Keys | Action |
|---|---|
| **Ctrl+Alt+Space** | Show or hide from anywhere |
| **Esc** | Shrink to the bubble |
| **Enter** | Send |
| **Shift+Enter** | New line |

## VS Code
Open Extensions > `...` > **Install from VSIX** and pick `code-buddy.vsix`. Select code and press **Ctrl+Alt+B**.

Saving a file with errors asks the buddy automatically (setting `codeBuddy.autoOnErrors`).

## Another PC
On the PC with the GPU, set the environment variable `OLLAMA_HOST=0.0.0.0`, restart Ollama and allow port 11434 on **private** networks only. In Code Buddy, open ⚙ and set the address to `http://<that-pc-ip>:11434`.

> Ollama has no password and the traffic is not encrypted. Only do this on a network you trust, and never expose the port to the internet.

## Privacy
- Your code goes only to the server you configure. A hosted API means your code leaves your PC.
- Screen watching is off at every start. It sends a picture of the whole monitor, including anything private that is visible.
- Settings (including an API key, in plain text) are stored in `%APPDATA%\CodeBuddy\config.json`.

## Development

```sh
python -m unittest discover tests
```

Issues and pull requests are welcome.

## License
MIT. See [LICENSE](LICENSE).
