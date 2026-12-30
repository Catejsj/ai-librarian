"""Give every word in the catalog an EmbeddingGemma vector (word by word, no sentences).

Why: the librarian matches words. "scary" and "horror" are different words, so plain word matching
treats them as unrelated. A word embedding places words with similar meaning close together, so the
librarian can find the k nearest catalog words to any word in a question.

Which words: every word in a book's subjects, plus description words that appear in 2+ books
(a word in one blurb only cannot connect a question to more than one book).

Needs Ollama running with the model pulled once:  ollama pull embeddinggemma
Usage:  .venv/bin/python tools/embed_words.py
Output: data/word_vectors.json  {model, dims, words: {word: [dims numbers]}}
"""

from __future__ import annotations

import json
import math
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from recsys import STOP  # noqa: E402

MODEL = "embeddinggemma"
DIMS = 256          # EmbeddingGemma is trained so its first 256 of 768 numbers still work (Matryoshka)
OLLAMA = "http://localhost:11434/api/embed"


def embed(texts: list[str]) -> list[list[float]]:
    body = json.dumps({"model": MODEL, "input": texts}).encode()
    req = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["embeddings"]


def shrink(v: list[float]) -> list[float]:
    v = v[:DIMS]
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [round(x / n, 4) for x in v]


def catalog_words(books: list[dict]) -> list[str]:
    tok = lambda t: {w for w in re.findall(r"[a-z]+", t.lower()) if len(w) > 2 and w not in STOP}
    subj, blurb = set(), Counter()
    for b in books:
        subj |= tok(" ".join(b["subjects"]) + " " + b["shelf"])
        blurb.update(tok(b["description"]))
    return sorted(subj | {w for w, c in blurb.items() if c >= 2})


def main():
    books = json.loads((ROOT / "data" / "books.json").read_text(encoding="utf-8"))
    vocab = catalog_words(books)
    print(f"{len(vocab)} catalog words", flush=True)
    out = {}
    for n in range(0, len(vocab), 256):
        batch = vocab[n: n + 256]
        for w, v in zip(batch, embed(batch)):
            out[w] = shrink(v)
        print(f"  {min(n + 256, len(vocab))}/{len(vocab)}", flush=True)
    path = ROOT / "data" / "word_vectors.json"
    path.write_text(json.dumps({"model": MODEL, "dims": DIMS, "words": out}, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {path.name}: {len(out)} words x {DIMS} numbers ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
