"""Compare ways of widening a question's words, on the same questions.

  none     : only the words the student typed
  lexicon  : + our hand-written everyday-word list (LEXICON)
  embed    : + the nearest catalog words by EmbeddingGemma, word by word
  both     : lexicon and embed together

Each question has the shelves a good answer should come from (decided before running).
Precision@6 = share of the 6 picks on a right shelf. "Empty" = questions with no answer at all.
Some question words are in the hand-written list, some are not (e.g. "galaxies", "sorcery", "emotions",
"equations", "procrastination"), so the list is not tested only on words it was written for.

Usage: .venv/bin/python tools/compare_expansion.py [--show]
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from recsys import Library  # noqa: E402

FIC = {"Classics", "Science Fiction", "Fantasy", "Mystery", "Poetry"}
TESTS = [
    ("a scary book for a rainy night", {"Mystery", "Classics", "Fantasy"}),
    ("how does money work", {"Business", "Economics", "Self-Improvement"}),
    ("learn coding", {"Programming", "Artificial Intelligence"}),
    ("funny books", FIC | {"Biography"}),
    ("robots and machines that think", {"Artificial Intelligence", "Science Fiction"}),
    ("the human brain", {"Psychology", "Science"}),
    ("spooky ghosts", {"Mystery", "Classics", "Fantasy"}),
    ("wizards and sorcery", {"Fantasy"}),
    ("getting rich and saving cash", {"Business", "Economics", "Self-Improvement"}),
    ("galaxies and stars", {"Science"}),
    ("spaceships and aliens", {"Science Fiction"}),
    ("murder and crime", {"Mystery"}),
    ("kings queens and empires", {"History", "Biography", "Classics"}),
    ("feelings and emotions", {"Psychology", "Self-Improvement", "Poetry"}),
    ("software engineering", {"Programming"}),
    ("procrastination and discipline", {"Self-Improvement", "Psychology"}),
    ("verses about love", {"Poetry"}),
    ("equations and numbers", {"Mathematics"}),
    ("startups and entrepreneurs", {"Business"}),
    ("stoic wisdom", {"Philosophy", "Self-Improvement"}),
]


def run(lib: Library, mode: str, show: bool) -> dict:
    lib.expansion = mode
    hits = total = empty = 0
    t = time.time()
    for q, good in TESTS:
        ans = lib.ask(q)
        picks = [] if ans.get("unclear") else ans["picks"]
        if not picks:
            empty += 1
        ok = sum(lib.by_id[p["id"]]["shelf"] in good for p in picks)
        hits += ok
        total += 6
        if show:
            print(f"  [{mode}] {q:34s} {ok}/6  related={ans['intent'].get('related', [])}")
    return {"precision": round(hits / total, 3), "empty": empty, "ms": round((time.time() - t) / len(TESTS) * 1000)}


def main():
    books = json.loads((ROOT / "data" / "books.json").read_text(encoding="utf-8"))
    lib = Library(books, cache=ROOT / "data" / "model.json")
    show = "--show" in sys.argv
    modes = ["none", "lexicon"] + (["embed", "both"] if lib.space.ok else [])
    res = {m: run(lib, m, show) for m in modes}
    for m, r in res.items():
        print(f"{m:8s} precision@6 {r['precision']:.3f}   empty {r['empty']}/{len(TESTS)}   {r['ms']} ms per question")
    (ROOT / "data" / "expansion_results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
