# AI Librarian

A library website that acts like a good librarian. Ask in plain words ("a short scary book",
"something like 1984 but not too long", "what should I read next") and it picks real books from the
catalog, says **why** it picked each one, matches how you like to learn, and tells you **which shelf**
to walk to.

![How the AI Librarian is built](docs/architecture.png)

## What it does

- **Search** over 511 real books from Open Library, ranked with BM25F, with typo and half-word matching.
- **Ask the librarian**: reads length, era, level, learning style, "like <book>" and "not <thing>" out
  of a normal question.
- **Similar words** with EmbeddingGemma, word by word: "spooky" also searches haunted and paranormal.
- **Recommendations**: content similarity (TF-IDF + k-nearest neighbours), "borrowed together"
  (item-item collaborative filtering), a fair quality score and your taste, mixed with weights tuned on
  held-out data, then re-ranked for variety (MMR).
- **Every pick explains itself** and shows its call number, floor, aisle, bay and shelf.

## Run it

Full step-by-step guide for **Windows, macOS and Linux**: [SETUP.md](SETUP.md). Quick version
(macOS/Linux; needs Python 3.10+):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run
```

The app opens in your browser. Sign in as a guest, or with any student ID.

**Optional: EmbeddingGemma.** The word map (`data/word_vectors.json`) is included. To embed new words
on the fly or rebuild the map, install [Ollama](https://ollama.com) and run:

```bash
ollama pull embeddinggemma
.venv/bin/python tools/embed_words.py
.venv/bin/python tools/compare_expansion.py
```

Without Ollama the app still works: known words use the saved map, others fall back to a small
hand-written word list.

## Read more

| Document | What it covers |
|---|---|
| [SETUP.md](SETUP.md) | Installing and running on Windows, macOS and Linux |
| [EXPLAINED.md](EXPLAINED.md) | The whole project in plain words |
| [BACKEND.md](BACKEND.md) | Every algorithm, why it was chosen, and the alternatives |
| [WORKSHEET.md](WORKSHEET.md) | Test questions with real answers, and what we changed because of them |
| [TEACHER-QA.md](TEACHER-QA.md) | Short answers to common questions about the back end |
| [PLAN.md](PLAN.md) | The problems the app solves and the design |

## Honest limits

- Borrowing history is **simulated** (260 pretend students) because there are no real loan records.
- The floor plan and number of copies are **demo data**.
- Book data comes from the [Open Library API](https://openlibrary.org/developers/api).
