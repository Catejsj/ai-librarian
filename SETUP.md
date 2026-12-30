# Setup guide (Windows, macOS, Linux)

The AI Librarian needs only **Python 3.10 or newer** and one package, **Flask**. Everything else
(search, recommendations, the 511 books, the word map) is included. It runs offline after setup.

Steps on every system: **1** install Python, **2** get the project, **3** make a virtual environment
and install Flask, **4** start it. About 5 minutes.

---

## Windows (10 or 11)

**1. Install Python**
- Download it from https://www.python.org/downloads/ and run the installer.
- On the first screen, tick **"Add python.exe to PATH"**, then click **Install Now**.
- Check it worked: open **PowerShell** (Start menu, type "PowerShell") and run:
  ```powershell
  python --version
  ```
  It should say `Python 3.10` or higher. If it opens the Microsoft Store instead, see Troubleshooting.

**2. Get the project**
- With Git: `git clone https://github.com/Catejsj/ai-librarian.git`
- Without Git: on the GitHub page click **Code → Download ZIP**, then right-click the ZIP and
  **Extract All**.

**3. Set it up** (in PowerShell, inside the project folder)
```powershell
cd ai-librarian
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

**4. Start it**
```powershell
.venv\Scripts\python app.py
```
Your browser opens the librarian. Press **Ctrl+C** in PowerShell to stop it.

---

## macOS

**1. Install Python**
- Download it from https://www.python.org/downloads/ and run the installer, **or** with Homebrew:
  `brew install python`.
- Check it worked: open **Terminal** (Spotlight, type "Terminal") and run:
  ```bash
  python3 --version
  ```

**2. Get the project**
```bash
git clone https://github.com/Catejsj/ai-librarian.git
```
(If macOS asks to install "command line developer tools" for git, click Install. Or use
**Code → Download ZIP** on GitHub and double-click the ZIP.)

**3. Set it up**
```bash
cd ai-librarian
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**4. Start it**
```bash
./run
```
or `.venv/bin/python app.py`. Press **Ctrl+C** to stop.

---

## Linux

**1. Install Python** (most distributions already have it; check with `python3 --version`)

| Distribution | Command |
|---|---|
| Ubuntu, Debian, Mint | `sudo apt install python3 python3-venv git` |
| Fedora | `sudo dnf install python3 git` |
| Arch, Manjaro, CachyOS | `sudo pacman -S python git` |
| openSUSE | `sudo zypper install python3 git` |

**2. Get the project**
```bash
git clone https://github.com/Catejsj/ai-librarian.git
```

**3. Set it up**
```bash
cd ai-librarian
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**4. Start it**
```bash
./run
```
or `.venv/bin/python app.py`. Press **Ctrl+C** to stop.

---

## Using it

- **The first page takes about 20 seconds** after starting: the app tests its recommenders on startup
  (the scores shown on the "How it works" page). If the browser shows an error, wait and refresh.
- Sign in as a **guest**, or as a **student** with any student ID and any password (demo sign-in).
  Students can also reserve books.
- Type in the big search box, or switch to **Ask the librarian** and ask in normal words.
- To start without opening a browser, add `--no-open`. To pick a port: set `PORT=8000` first
  (Windows PowerShell: `$env:PORT=8000`).

---

## Optional: EmbeddingGemma (similar words)

Not needed to run the app: the word map `data/word_vectors.json` is already included. You only need
this to embed brand-new words on the fly, or to rebuild the map after changing the books.

1. Install **Ollama** from https://ollama.com/download (Windows and macOS: installer; Linux: the
   one-line install script on that page).
2. Download the model (about 600 MB):
   ```bash
   ollama pull embeddinggemma
   ```
3. Rebuild the word map and rerun the 20-question test:

   | System | Commands |
   |---|---|
   | Windows | `.venv\Scripts\python tools\embed_words.py` then `.venv\Scripts\python tools\compare_expansion.py` |
   | macOS, Linux | `.venv/bin/python tools/embed_words.py` then `.venv/bin/python tools/compare_expansion.py` |

Without Ollama the app still works: known words use the saved map, others fall back to a small
hand-written word list.

---

## Optional: rebuild the book catalog

`tools/fetch_catalog.py` downloads the books again from Open Library (needs internet, a few minutes,
saves a cache in `data/raw/`). The included `data/books.json` is enough to run the app.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Windows: `python` opens the Microsoft Store | Reinstall Python from python.org with **"Add python.exe to PATH"** ticked, or turn off *Settings → Apps → Advanced app settings → App execution aliases → python.exe* |
| `python3: command not found` (macOS/Linux) | Install Python as in step 1. On Windows the command is `python`, not `python3` |
| `No module named venv` / `ensurepip is not available` (Ubuntu/Debian) | `sudo apt install python3-venv` |
| `./run: Permission denied` | `chmod +x run`, or start with `.venv/bin/python app.py` |
| `No module named flask` | You skipped step 3, or started it with the system Python. Use the `.venv` commands exactly as above |
| Python older than 3.10 | Install a newer Python from python.org (the code uses 3.10 features) |
| Browser says it can't connect | Wait about 20 seconds after starting, then refresh |
| The browser did not open | Open the address printed in the terminal, e.g. `http://127.0.0.1:52341/` |
| Port already in use | The app picks a free port by itself; if you set `PORT`, choose another number |
| PowerShell blocks scripts | Not needed: the commands above call `.venv\Scripts\python` directly, without "activating" anything |

Tested on Linux with Python 3.10 and 3.14, including with a non-UTF-8 system encoding (as Windows
uses), so book titles with accents load correctly everywhere.
