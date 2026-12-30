"""The librarian's brain: search, recommendations, explanations and an honest evaluation.

Pure Python, no extra packages. Everything here answers a library problem:
  - "I don't know the exact title"    -> BM25 search over title, author, subjects and blurb,
                                          with prefix matching and one-typo tolerance.
  - "What else is like this book?"     -> content similarity (TF-IDF cosine over subjects + blurb)
                                          blended with co-borrowing ("students who borrowed this...").
  - "What should *I* read next?"       -> a taste profile built from what you open, save and reserve,
                                          scored against every book, then re-ranked for variety (MMR).
  - "I can only describe what I want"  -> the question is parsed into topic, length, era, a seed
                                          book ("like Dune") and exclusions, then answered with reasons.
  - "Why should I trust this?"         -> every pick carries its reason and its score breakdown,
                                          and the hybrid is measured against simpler methods.
The borrowing history is SIMULATED (no real student data exists for a demo); it is generated
from reader tastes over real Open Library books and labelled as simulated wherever it is shown.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

STOP = set("""a an the of for and or to in on about with by is are was be it its this that as at from into
than then so very some any me my i you your we our want looking look need something book books read reading
like similar recommend give show find please good great best new more most other which what who how can could
would should one two also just really kind sort type about over under""".split())

# Everyday words -> words the catalog's subjects actually use.
LEXICON = {
    "money": "economics finance money wealth investing", "invest": "investing stocks finance", "investing": "investing stocks finance",
    "rich": "wealth money finance", "stocks": "stocks investing", "economy": "economics",
    "ai": "artificial intelligence machine learning", "robots": "robots artificial intelligence", "robot": "robots artificial intelligence",
    "coding": "programming computer software", "code": "programming software", "python": "python programming",
    "maths": "mathematics", "math": "mathematics", "numbers": "mathematics statistics",
    "mind": "psychology mind brain", "brain": "brain psychology neuroscience", "habits": "habits self-help success",
    "productivity": "success self-help time management", "motivation": "motivation success self-help",
    "space": "space astronomy universe", "universe": "universe cosmology astronomy", "stars": "astronomy stars",
    "scary": "horror", "spooky": "horror ghosts", "funny": "humor", "love": "love romance", "romantic": "romance love",
    "magic": "magic fantasy wizards", "dragons": "dragons fantasy", "wizards": "wizards magic",
    "detective": "detective mystery", "murder": "murder mystery crime", "crime": "crime mystery",
    "future": "future dystopias science fiction", "dystopia": "dystopias totalitarianism", "aliens": "extraterrestrial science fiction",
    "war": "war history", "ancient": "ancient civilization history", "empire": "empire history",
    "meaning": "meaning philosophy life", "ethics": "ethics philosophy", "life": "life biography",
    "memoir": "biography autobiography memoir", "startup": "business entrepreneurship", "leadership": "leadership management",
    "poems": "poetry poems", "poem": "poetry", "science": "science",
}
# Themes glue books together when their own subject words differ ("Ingsoc" and "Firemen" are both dystopias).
THEMES = {
    "dystopia": "dystopia dystopias totalitarian totalitarianism surveillance censorship authoritarian oppressive regime",
    "space": "space astronomy universe cosmology planets galaxies astrophysics stars outer",
    "magic": "magic wizards witches sorcery spells enchant",
    "dragons": "dragons",
    "detective": "detective detectives sleuth private investigators sherlock holmes poirot whodunit",
    "horror": "horror ghost ghosts haunted vampires supernatural monsters",
    "romance": "romance love courtship marriage",
    "war": "war wars battle soldiers military",
    "adventure": "adventure voyages quest journey treasure",
    "children": "children's juvenile kids childhood",
    "philosophy": "philosophy philosophers ethics stoicism existentialism metaphysics",
    "spirituality": "spiritual spirituality religion god meditation buddhism",
    "money": "finance financial money wealth personal investing investment stocks",
    "economics": "economics economy markets capitalism",
    "programming": "programming software code coding python javascript computer",
    "ai": "artificial intelligence machine learning neural deep robots",
    "maths": "mathematics mathematical algebra geometry calculus statistics",
    "mind": "psychology mind brain behavior cognitive neuroscience emotions",
    "habits": "self-help habits success motivation productivity personal development",
    "life-story": "biography autobiography memoir memoirs",
    "humor": "humor humorous comedy funny satire",
    "science": "science physics chemistry biology evolution genetics",
    "poetry": "poetry poems poets verse",
    "history": "history historical ancient civilization empire",
    "leadership": "leadership management business entrepreneurship startups",
}
FICTION = {"Classics", "Science Fiction", "Fantasy", "Mystery", "Poetry"}
THEME_WORDS = {t: set(v.split()) for t, v in THEMES.items()}


def themes_of(b: dict) -> set:
    text = set(re.findall(r"[a-z']+", (" ".join(b["subjects"]) + " " + b["shelf"]).lower()))
    blurb = set(re.findall(r"[a-z']+", b["description"].lower()))
    out = {t for t, ws in THEME_WORDS.items() if text & ws}
    out |= {t for t, ws in THEME_WORDS.items() if len(blurb & ws) >= 2}
    return out


# How a book teaches. Learning styles are a preference, not a diagnosis (Pashler et al. 2008
# found little evidence that matching style improves results), so the librarian uses it as a
# gentle nudge, never a filter.
STYLE_NAMES = {"story": "through stories", "hands-on": "by doing", "visual": "with pictures", "ideas": "through big ideas"}
STYLE_CUES = {
    "visual": re.compile(r"pictorial|illustrat|comic|graphic novel|picture book|diagram|atlas|cartoon"),
    "hands-on": re.compile(r"handbook|workbook|exercises?|problems|how[- ]to|step[- ]by[- ]step|practical|tutorial|hands[- ]on|projects|recipes|techniques|programming|python|javascript"),
}
STORY_SHELVES = FICTION | {"Biography", "History"}


def style_of(b: dict) -> str:
    subj = " ".join(b["subjects"]).lower()
    blurb = b["description"].lower()
    if STYLE_CUES["visual"].search(subj):
        return "visual"
    if b["shelf"] not in STORY_SHELVES and (STYLE_CUES["hands-on"].search(subj) or len(STYLE_CUES["hands-on"].findall(blurb)) >= 2):
        return "hands-on"
    if b["shelf"] in STORY_SHELVES or re.search(r"memoir|biograph|autobiograph|fiction|novel", subj):
        return "story"
    return "ideas"


STYLE_ASK = [
    ("hands-on", re.compile(r"\b(by doing|hands[- ]on|practi[cs]e|practical|exercises?|projects?|step by step|learn by|examples)\b")),
    ("visual", re.compile(r"\b(visual|pictures?|illustrated|diagrams?|images?|comics?|graphic)\b")),
    ("story", re.compile(r"\b(stories|story|narrative|through a story|real people|true story)\b")),
    ("ideas", re.compile(r"\b(theory|deep|big ideas|concepts?|why things|in depth)\b")),
]


SHORT = re.compile(r"\b(short|quick|weekend|light|small|easy read|one sitting|under \d+ pages)\b")
LONG = re.compile(r"\b(long|big|epic|chunky|immersive|series)\b")
RECENT = re.compile(r"\b(recent|new|modern|latest|contemporary)\b")
CLASSIC = re.compile(r"\b(classic|old|timeless|older)\b")
BEGINNER = re.compile(r"\b(beginner|beginners|intro|introduction|basics|starting out|new to|first)\b")
LIKE = re.compile(r"\b(?:like|similar to|same as|reminds? me of)\s+(.+?)(?:\s+but\b|$)")
NOT = re.compile(r"\b(?:not|no|without|except)\s+([a-z ]+?)(?:\s+(?:and|but)\b|[,.]|$)")
# "Use what you know about me": these phrases are a request to use the reader's history, not a topic.
_DID = r"i(?:'ve| have)?\s*(?:like|liked|love|loved|enjoy|enjoyed|read|saved|reserved|opened)"
MINE = re.compile(
    r"\b(?:(?:based on|from|using|going by)\s+(?:what|the (?:books|ones|stuff)|things)\s+" + _DID
    + r"|(?:like|similar to)\s+(?:the\s+)?(?:ones|books|stuff)\s+" + _DID
    + r"|(?:my|me)\s+(?:taste|tastes|history|shelf|saved books|favou?rites?|interests?)"
    + r"|for me|i(?:'d| would)\s+(?:like|love|enjoy)|suits? me|(?:read|try) next|what (?:should|can|could) i read"
    + r"|recommend(?: me)?|suggest(?: me)?|surprise me|pick for me)\b")


def stem(w: str) -> str:
    for suf in ("ings", "ing", "ies", "ied", "ers", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf in ("ies", "ied") else "")
    return w


def words(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z0-9+#]+", text.lower()) if w not in STOP and len(w) > 1]


def within_one(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = j = edits = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            i += 1; j += 1; continue
        edits += 1
        if edits > 1:
            return False
        if len(a) > len(b): i += 1
        elif len(b) > len(a): j += 1
        elif i + 1 < len(a) and j + 1 < len(b) and a[i + 1] == b[j] and a[i] == b[j + 1]: i += 2; j += 2
        else: i += 1; j += 1
    return edits + (len(a) - i) + (len(b) - j) <= 1


def cosine(a: dict, b: dict) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(w * b.get(t, 0.0) for t, w in a.items())


def unit(v: dict) -> dict:
    n = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {t: x / n for t, x in v.items()}


class WordSpace:
    """Word-by-word meaning with EmbeddingGemma.

    Every catalog word has a vector (tools/embed_words.py). A question word is compared with every
    catalog word by cosine similarity, and its k nearest neighbours become extra search words:
    "scary" -> horror, terror, ghost. Only single words are compared, never whole sentences.
    A question word not in the catalog is embedded on the spot by the local Ollama server; if that
    is not running, the librarian falls back to its hand-written word list (LEXICON).
    """

    def __init__(self, path: Path):
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"words": {}, "dims": 256, "model": "embeddinggemma"}
        self.model, self.dims = data["model"], data["dims"]
        raw: dict[str, list[float]] = data["words"]
        # Hubness fix: single-word vectors all share one common direction, so even unrelated words
        # score about 0.65 and a few "hub" words (title, guan, jia) look close to everything.
        # Subtracting the average word vector removes that shared part; what is left is meaning.
        n = max(len(raw), 1)
        self.mean = [sum(col) / n for col in zip(*raw.values())] if raw else []
        self.vecs = {w: self._center(v) for w, v in raw.items()}
        self.items = list(self.vecs.items())
        self.extra: dict[str, list[float] | None] = {}
        self.ok = bool(self.vecs)

    def _center(self, v: list[float]) -> list[float]:
        c = [a - m for a, m in zip(v, self.mean)]
        norm = math.sqrt(sum(x * x for x in c)) or 1.0
        return [x / norm for x in c]

    def vector(self, w: str) -> list[float] | None:
        if w in self.vecs:
            return self.vecs[w]
        if w not in self.extra:
            try:
                body = json.dumps({"model": self.model, "input": [w]}).encode()
                req = urllib.request.Request("http://localhost:11434/api/embed", body, {"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=3) as r:
                    v = json.load(r)["embeddings"][0][: self.dims]
                n = math.sqrt(sum(x * x for x in v)) or 1.0
                self.extra[w] = self._center([x / n for x in v])
            except Exception:
                self.extra[w] = None
        return self.extra[w]

    def nearest(self, w: str, k: int = 4, floor: float = 0.45) -> list[tuple[str, float]]:
        """The k catalog words closest in meaning to w (cosine >= floor), w itself left out."""
        v = self.vector(w)
        if not v:
            return []
        sims = [(sum(a * b for a, b in zip(v, u)), x) for x, u in self.items if x != w]
        sims.sort(reverse=True)
        return [(x, round(c, 3)) for c, x in sims[:k] if c >= floor]


class Library:
    FIELDS = {"title": 3.0, "author": 2.0, "subjects": 2.2, "shelf": 1.6, "description": 1.0}

    def __init__(self, books: list[dict], cache: Path | None = None, students: int = 260):
        self.books = books
        self.by_id = {b["id"]: b for b in books}
        self.ids = [b["id"] for b in books]
        self._index()
        key = hashlib.sha1(json.dumps([b["id"] for b in books]).encode()).hexdigest()[:12]
        cached = json.loads(cache.read_text(encoding="utf-8")) if cache and cache.exists() else {}
        if cached.get("key") == key:
            self.neighbors, self.loans = cached["neighbors"], cached["loans"]
        else:
            self.neighbors = {i: self._content_neighbors(i, 40) for i in self.ids}
            self.loans = self._simulate_loans(students)
            if cache:
                cache.write_text(json.dumps({"key": key, "neighbors": self.neighbors, "loans": self.loans}), encoding="utf-8")
        self._fit_cf(self.loans)
        fresh = cached.get("key") == key
        self.w = cached.get("weights") if fresh else None
        self.metrics = cached.get("metrics") if fresh else None
        self._cache, self._key = cache, key
        self.space = WordSpace((cache.parent if cache else Path("data")) / "word_vectors.json")
        self.expansion = "both" if self.space.ok else "lexicon"   # "embed", "lexicon", "both" or "none"

    # ---------- indexing ----------
    def _fields(self, b: dict) -> dict:
        return {"title": b["title"], "author": b["author"], "subjects": " ".join(b["subjects"]),
                "shelf": " ".join(b["shelves"]), "description": b["description"]}

    def _index(self):
        self.tf, self.len, df = {}, {}, Counter()
        for b in self.books:
            tf: dict = defaultdict(float)
            for field, weight in self.FIELDS.items():
                for w in words(self._fields(b)[field]):
                    tf[w] += weight
            self.tf[b["id"]] = tf
            self.len[b["id"]] = sum(tf.values())
            df.update(tf.keys())
        n = len(self.books)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self.avglen = sum(self.len.values()) / n
        self.vocab = sorted(self.idf)
        # TF-IDF vectors for similarity: subjects and blurb carry the "aboutness", not titles
        # Words found in a single book can never make two books similar, but they swamp the shared
        # ones in the vector length, so they are left out. Whole subjects count as phrases too.
        raw, sdf = {}, Counter()
        for b in self.books:
            tf = Counter()
            for w in words(" ".join(b["subjects"])):
                tf[w] += 2
            for subj in b["subjects"]:
                tf["s:" + subj.lower()] += 3
            for w in words(b["description"]):
                tf[w] += 1
            for sh in b["shelves"]:
                tf["shelf:" + sh] += 3
            for t in themes_of(b):
                tf["theme:" + t] += 5
            raw[b["id"]] = tf
            sdf.update(tf.keys())
        sidf = {t: math.log(n / d) for t, d in sdf.items()}
        self.vec = {i: unit({t: (1 + math.log(c)) * sidf[t] for t, c in tf.items() if sdf[t] >= 2})
                    for i, tf in raw.items()}
        # quality prior: Bayesian average rating, plus how many people actually read it
        rated = [b for b in self.books if b["ratings"]]
        mean = sum(b["rating"] * b["ratings"] for b in rated) / max(1, sum(b["ratings"] for b in rated))
        self.mean_rating = mean
        top_readers = max(math.log1p(b["readers"] + b["wants"]) for b in self.books) or 1
        self.quality = {}
        for b in self.books:
            bayes = (mean * 25 + b["rating"] * b["ratings"]) / (25 + b["ratings"])
            pop = math.log1p(b["readers"] + b["wants"]) / top_readers
            self.quality[b["id"]] = round(0.6 * (bayes - 3) / 2 + 0.4 * pop, 4)

    def _content_neighbors(self, i: str, k: int) -> list:
        v = self.vec[i]
        sims = [(cosine(v, self.vec[j]), j) for j in self.ids if j != i]
        sims.sort(reverse=True)
        return [[j, round(s, 4)] for s, j in sims[:k]]

    def content_sim(self, i: str, j: str) -> float:
        return cosine(self.vec[i], self.vec[j])

    # ---------- simulated borrowing (labelled as simulated in the app) ----------
    def _simulate_loans(self, students: int) -> list:
        rnd = random.Random(42)
        shelves = sorted({b["shelf"] for b in self.books})
        on = defaultdict(list)
        for b in self.books:
            on[b["shelf"]].append(b["id"])
        loans = []
        for s in range(students):
            likes = rnd.sample(shelves, rnd.choice([1, 2, 2, 3]))
            seen, history = set(), []
            n = rnd.randint(7, 15)
            anchor = rnd.choice(on[likes[0]])
            while len(history) < n:
                r = rnd.random()
                if r < 0.55 and history:                     # follow taste: a neighbour of something read
                    base = rnd.choice(history[-3:])
                    pool = [j for j, _ in self.neighbors[base][:12]]
                elif r < 0.85:                               # browse a favourite shelf
                    pool = on[rnd.choice(likes)]
                else:                                        # a popular book anyone might pick
                    pool = sorted(self.ids, key=lambda i: -self.quality[i])[:60]
                pool = [p for p in pool if p not in seen] or [anchor]
                weights = [0.3 + max(0.0, self.quality[p]) for p in pool]
                pick = rnd.choices(pool, weights)[0]
                if pick not in seen:
                    seen.add(pick)
                    history.append(pick)
            loans.append(history)
        return loans

    def _fit_cf(self, loans: list):
        self.borrows, co = Counter(), defaultdict(Counter)
        for h in loans:
            uniq = list(dict.fromkeys(h))
            self.borrows.update(uniq)
            for a in uniq:
                for b in uniq:
                    if a != b:
                        co[a][b] += 1
        self.cf = {}
        for a, row in co.items():
            self.cf[a] = {b: c / math.sqrt(self.borrows[a] * self.borrows[b]) for b, c in row.items()}

    # ---------- search ----------
    def expand(self, term: str) -> list[tuple[str, float]]:
        if term in self.idf:
            out = [(term, 1.0)]
        else:
            out = []
        if len(term) >= 3:
            lo = _bisect(self.vocab, term)
            for t in self.vocab[lo: lo + 40]:
                if not t.startswith(term):
                    break
                if t != term:
                    out.append((t, 0.7))
        if not out and len(term) >= 5:
            out = [(t, 0.6) for t in self.vocab if abs(len(t) - len(term)) <= 1 and within_one(term, t)]
        return out

    def bm25(self, query: str, k1=1.3, b=0.72, require_all: bool = True) -> dict:
        scores, hit = defaultdict(float), defaultdict(set)
        terms = words(query)
        for qt in terms:
            for t, factor in self.expand(qt):
                idf = self.idf[t]
                for i in self.ids:
                    f = self.tf[i].get(t)
                    if f:
                        norm = f * (k1 + 1) / (f + k1 * (1 - b + b * self.len[i] / self.avglen))
                        scores[i] += factor * idf * norm
                        hit[i].add(qt)
        if not require_all:
            return dict(scores)
        return {i: s for i, s in scores.items() if len(hit[i]) == len(set(terms))} or dict(scores)

    def search(self, query: str, limit: int = 60) -> list[dict]:
        scores = self.bm25(query)
        top = max(scores.values(), default=1) or 1
        ranked = sorted(scores, key=lambda i: -(scores[i] / top + 0.15 * self.quality[i]))
        return [{"id": i, "score": round(scores[i] / top, 3)} for i in ranked[:limit]]

    # ---------- recommendations ----------
    def profile(self, events: list[dict]) -> dict:
        """Taste vector from what the reader did. Later and stronger actions count more."""
        weight = {"view": 1.0, "save": 3.0, "reserve": 4.0, "pick": 3.0, "dislike": -2.5}
        prof = defaultdict(float)
        for age, e in enumerate(reversed(events[-40:])):
            if e["id"] in self.vec:
                w = weight.get(e["kind"], 1.0) * (0.93 ** age)
                for t, x in self.vec[e["id"]].items():
                    prof[t] += w * x
        return unit({t: x for t, x in prof.items() if x > 0})

    def _mmr(self, scored: list[tuple[float, str]], k: int, lam: float = 0.72) -> list[str]:
        """Maximal Marginal Relevance: each next pick trades relevance against being too close to
        what is already chosen, so a list is not ten copies of the same book."""
        pool = sorted(scored, reverse=True)[: k * 5]
        chosen = []
        while pool and len(chosen) < k:
            best, best_v = None, -1e9
            for s, i in pool:
                redundancy = max((self.content_sim(i, j) for j in chosen), default=0.0)
                v = lam * s - (1 - lam) * redundancy
                if v > best_v:
                    best, best_v = (s, i), v
            assert best is not None
            pool.remove(best)
            chosen.append(best[1])
        return chosen

    def _cf_from(self, seeds: dict, i: str) -> float:
        return sum(w * self.cf.get(s, {}).get(i, 0.0) for s, w in seeds.items()) / (sum(abs(w) for w in seeds.values()) or 1)

    def recommend(self, events: list[dict], k: int = 12, exclude: set | None = None, shelf: str | None = None,
                  fit=None) -> list[dict]:
        """Picked for you. `fit(book)` (optional) multiplies each score, so Ask can add wishes like "short"."""
        exclude = set(exclude or ()) | {e["id"] for e in events if e["kind"] in ("reserve", "dislike")}
        prof = self.profile(events)
        seeds = defaultdict(float)
        for e in events[-20:]:
            if e["kind"] != "dislike":
                seeds[e["id"]] += {"view": 1, "save": 3, "reserve": 4, "pick": 3}.get(e["kind"], 1)
        scored, parts = [], {}
        for i in self.ids:
            if i in exclude or i in seeds or (shelf and shelf not in self.by_id[i]["shelves"]):
                continue
            taste = cosine(prof, self.vec[i]) if prof else 0.0
            together = min(1.0, self._cf_from(seeds, i) * 3) if seeds else 0.0
            q = self.quality[i]
            w = self.w or {"taste": 0.55, "together": 0.25, "quality": 0.20}
            s = (w["taste"] * taste + w["together"] * together + w["quality"] * q) if prof else q
            if fit:
                s *= fit(self.by_id[i])
            parts[i] = {"taste": taste, "together": together, "quality": q}
            scored.append((s, i))
        picks = self._mmr(scored, k, (self.w or {}).get("lam", 0.72))
        return [self._explain(i, parts[i], seeds, prof) for i in picks]

    def similar(self, book_id: str, k: int = 8) -> list[dict]:
        seeds = {book_id: 1.0}
        scored, parts = [], {}
        top = self.neighbors[book_id][0][1] or 1
        for j, c in self.neighbors[book_id][:30]:
            if c < top * 0.3:
                break
            t = min(1.0, self.cf.get(book_id, {}).get(j, 0.0) * 3)
            q = self.quality[j]
            parts[j] = {"taste": c / top, "together": t, "quality": q}
            scored.append((0.75 * c / top + 0.15 * t + 0.1 * max(0.0, q), j))
        return [self._explain(j, parts[j], seeds, self.vec[book_id]) for j in self._mmr(scored, k, 0.8)]

    def _explain(self, i: str, part: dict, seeds: dict, prof: dict) -> dict:
        """Short, factual reasons, strongest first. Nothing here is invented: each line is read off
        the book's own subjects, the borrowing data or its Open Library rating."""
        b = self.by_id[i]
        reasons = []
        short = lambda t: t if len(t) <= 30 else t[:28].rstrip(" ,:;") + "..."
        if seeds:
            src = max(seeds, key=lambda s: seeds[s] * (self.content_sim(s, i) + self.cf.get(s, {}).get(i, 0)))
            sb = self.by_id[src]
            mine = {y.lower() for y in sb["subjects"]}
            shared = [x.lower() for x in b["subjects"] if x.lower() in mine][:2]
            if shared:
                reasons.append(f"Shares {' and '.join(shared)} with {short(sb['title'])}")
            elif part["taste"] > 0.12:
                reasons.append(f"Close in theme to {short(sb['title'])}")
            if part["together"] > 0.15:
                reasons.append(f"Often borrowed with {short(sb['title'])}")
        elif prof and part["taste"] > 0.1:
            reasons.append("Close to what you've been reading")
        if b["ratings"] >= 10 and b["rating"] >= 4:
            reasons.append(f"Rated {b['rating']:.1f} by {b['ratings']:,} readers")
        elif b["readers"] > 500:
            reasons.append(f"Read by {b['readers']:,} people")
        if not reasons:
            reasons.append(f"A well-read pick from {b['shelf']}")
        return {"id": i, "reasons": reasons[:3], "parts": {k: round(max(0.0, v), 3) for k, v in part.items()}}

    # ---------- word by word: widen a question's words ----------
    def expand_topic(self, topic: list[str]) -> list[tuple[str, float]]:
        """Each question word keeps weight 1; related words join with a lower weight.
        embed: its nearest catalog words by EmbeddingGemma (weight = similarity x 0.8).
        lexicon: the hand-written word list (weight 1, as before).
        One word per root: fear / feared / fearful all search as "fear", so only the closest is kept,
        and a neighbour with the same root as a question word is skipped (it would count twice)."""
        out: dict[str, float] = {}
        roots = {stem(w) for w in topic}
        for w in topic:
            out[w] = 1.0
            if self.expansion in ("embed", "both") and self.space.ok:
                kept = 0
                for x, c in self.space.nearest(w, k=12):
                    r = stem(x)
                    if r in self.idf and r not in roots and kept < 4:
                        roots.add(r)
                        kept += 1
                        out[x] = max(out.get(x, 0), 0.8 * c)
            if self.expansion in ("lexicon", "both") or (self.expansion == "embed" and not self.space.ok):
                for x in LEXICON.get(w, "").split():
                    out[x] = max(out.get(x, 0), 1.0)
        return list(out.items())

    def bm25_weighted(self, pairs: list[tuple[str, float]], k1=1.3, b=0.72) -> dict:
        """BM25 where each search word carries its own weight (any word may match)."""
        scores = defaultdict(float)
        for word, weight in pairs:
            for qt in words(word):
                for t, factor in self.expand(qt):
                    idf = self.idf[t]
                    for i in self.ids:
                        f = self.tf[i].get(t)
                        if f:
                            scores[i] += weight * factor * idf * f * (k1 + 1) / (f + k1 * (1 - b + b * self.len[i] / self.avglen))
        return dict(scores)

    # ---------- questions in plain words ----------
    def ask(self, question: str, events: list[dict] | None = None, k: int = 6) -> dict:
        q = question.lower().strip()
        mine = bool(MINE.search(q))                 # "based on what I like", "for me", "read next"...
        q = MINE.sub(" ", q)
        q = re.sub(r"\bnot (too |very |that )?long\b", "short", q)
        q = re.sub(r"\bnot (too |very |that )?short\b", "long", q)
        q = re.sub(r"\bnot (too |very |that )?(technical|hard|difficult|complicated|mathy)\b", "beginner", q)
        q = re.sub(r"\bwithout (the )?maths?\b", "beginner", q)
        q = re.sub(r"\b(i|we) (really |do |would )?(like|love|enjoy|prefer)\b", " ", q)   # "I like X" is a wish, not "like <book>"
        q = re.sub(r"\b(real people|real life|true stor(y|ies)|real stor(y|ies))\b", "biography true story", q)
        style = next((name for name, rx in STYLE_ASK if rx.search(q)), None)
        intent = {"length": "short" if SHORT.search(q) else "long" if LONG.search(q) else None, "style": style,
                  "era": "recent" if RECENT.search(q) else "classic" if CLASSIC.search(q) else None,
                  "beginner": bool(BEGINNER.search(q)), "like": None, "avoid": [], "mine": mine}
        seed = None
        m = LIKE.search(q)
        if m:
            hits = self.search(m.group(1), 1)
            if hits:
                seed = hits[0]["id"]
                intent["like"] = self.by_id[seed]["title"]
                q = q[: m.start()]
        for m in NOT.finditer(q):
            intent["avoid"] += words(m.group(1))
        q = NOT.sub(" ", q)
        skip = {"short", "quick", "long", "recent", "classic", "old", "modern", "beginner", "beginners", "easy", "light",
                "really", "work", "works", "about", "book", "story", "stories", "introduction", "intro", "basics", "first",
                "understand", "learn", "learning", "know", "explain", "explains", "explained", "want", "something", "mood", "does", "work", "step", "good", "great", "nice", "books", "read",
                "doing", "hands", "practice", "practical", "exercises", "projects", "examples", "visual", "pictures",
                "illustrated", "diagrams", "theory", "deep", "concepts", "narrative", "best", "style", "way", "read",
                "recommend", "suggest", "next", "should", "based", "anything", "some", "give", "show", "find", "more"}
        topic = [w for w in re.findall(r"[a-z0-9+#]+", q) if w not in STOP and w not in skip and len(w) > 1]
        prof = self.profile(events or [])
        history = {e["id"] for e in (events or [])}
        if mine and not topic and not seed:
            return self._for_you(intent, events or [], prof, history, k)
        pairs = self.expand_topic(topic)
        intent["related"] = sorted({w for w, f in pairs if f < 1 and w not in topic})[:8]
        expanded = " ".join(w for w, _ in pairs)
        rel = {}
        if expanded:
            raw = self.bm25_weighted(pairs)
            top = max(raw.values(), default=1) or 1
            wanted_words = set(words(expanded))
            wanted_themes = {t for t, ws in THEME_WORDS.items() if {stem(w) for w in ws} & wanted_words or ws & set(expanded.split())}
            for i, sc in raw.items():
                b = self.by_id[i]
                on_topic = set(words(" ".join(b["subjects"]) + " " + b["shelf"])) & wanted_words or themes_of(b) & wanted_themes
                r = sc / top
                if on_topic or r >= 0.6:                     # a passing mention in a blurb is not enough
                    rel[i] = r if on_topic else r * 0.6
        if seed:
            top_c = self.neighbors[seed][0][1] or 1
            for j, c in self.neighbors[seed]:
                rel[j] = max(rel.get(j, 0), c / top_c)
            rel.pop(seed, None)
        rel = {i: r for i, r in rel.items() if r >= 0.22}       # only books that actually match
        scored, parts = [], {}
        for i, r in rel.items():
            b = self.by_id[i]
            if any(a in self.tf[i] for a in intent["avoid"]) or (mine and i in history):
                continue
            fit = self._fit(b, intent)
            taste = cosine(prof, self.vec[i]) if prof else 0.0
            if mine and prof:                                    # "fantasy I would like": taste counts more
                s = fit * (0.50 * r + 0.15 * max(0.0, self.quality[i]) + 0.35 * taste)
            else:
                s = fit * (0.62 * r + 0.23 * max(0.0, self.quality[i]) + 0.15 * taste)
            parts[i] = {"taste": taste, "together": self.cf.get(seed, {}).get(i, 0.0) if seed else 0.0, "quality": self.quality[i], "match": r}
            scored.append((s, i))
        picks = self._mmr(scored, k, 0.75)
        out = []
        for i in picks:
            b, why = self.by_id[i], []
            if seed:
                shared = [x for x in b["subjects"] if x.lower() in {y.lower() for y in self.by_id[seed]["subjects"]}][:3]
                why.append(f"Shares {', '.join(s.lower() for s in shared)} with {intent['like']}" if shared else f"Readers of {intent['like']} rate it close in theme")
            matched, used = [], set()
            for subj in b["subjects"]:
                if ":" in subj:
                    continue
                ws = set(words(subj))
                if ws & set(words(expanded)) and not ws <= used:
                    matched.append(subj.lower())
                    used |= ws
            if matched:
                why.append("About " + ", ".join(matched[:2]))
            if intent["length"] == "short" and b["pages"]:
                why.append(f"{b['pages']} pages")
            if intent["style"] and style_of(b) == intent["style"]:
                why.append(f"Teaches {STYLE_NAMES[intent['style']]}")
            if intent["era"] and b["year"]:
                why.append(f"First published {b['year']}")
            if b["ratings"] >= 10:
                why.append(f"Rated {b['rating']:.1f} by {b['ratings']:,} readers")
            out.append({"id": i, "reasons": why[:3], "parts": {k: round(max(0.0, v), 3) for k, v in parts[i].items()}})
        if not out:
            out = self._open_picks(prof, k, history)
            heard = f'I could not match "{" ".join(topic)}" to anything on our shelves. ' if topic else "That is a wide-open question. "
            said = heard + ("Here are books close to what you have liked so far. " if prof else "Here are the most-loved books across different shelves. ") \
                + "Tell me a subject, a mood, a length or a book you enjoyed and I will narrow it down."
            return {"intent": intent, "topic": topic, "picks": out, "said": said, "unclear": True}
        said = self._say(intent, topic, out)
        if intent["style"] and not any(style_of(self.by_id[p["id"]]) == intent["style"] for p in out):
            said += f" None of our books on this teach {STYLE_NAMES[intent['style']]}, so these are the closest matches instead."
        return {"intent": intent, "topic": topic, "picks": out, "said": said, "unclear": False}

    def _fit(self, b: dict, intent: dict) -> float:
        """How well a book fits the wishes (length, level, era, learning style). 1 = fits; lower = pushed down."""
        fit = 1.0
        if intent["length"] == "short" and b["pages"]:
            fit *= 1.0 if b["pages"] <= 300 else 0.45
        if intent["beginner"] and b["shelf"] not in FICTION and b["pages"] and b["pages"] > 450:
            fit *= 0.5
        if intent["length"] == "long" and b["pages"]:
            fit *= 1.0 if b["pages"] >= 450 else 0.6
        if intent["era"] == "recent" and b["year"]:
            fit *= 1.0 if b["year"] >= 1995 else 0.5
        if intent["era"] == "classic" and b["year"]:
            fit *= 1.0 if b["year"] < 1960 else 0.55
        if intent["style"]:
            fit *= 1.0 if style_of(b) == intent["style"] else 0.7   # a nudge, not a wall
        return fit

    def _for_you(self, intent: dict, events: list, prof: dict, history: set, k: int) -> dict:
        """'Recommend me something based on what I like': the Picked-for-you engine, plus the wishes."""
        if not prof:
            out = self._open_picks({}, k, history)
            said = ("I do not know your taste yet. Open, save or reserve a few books, or tell me a book you enjoyed, "
                    "and I will pick for you. For now, here are the most-loved books across different shelves.")
            return {"intent": intent, "topic": [], "picks": out, "said": said, "unclear": True}
        picks = self.recommend(events, k=k, exclude=history, fit=lambda b: self._fit(b, intent))
        out = []
        for p in picks:
            b = self.by_id[p["id"]]
            extra = []
            if intent["length"] == "short" and b["pages"]:
                extra.append(f"{b['pages']} pages")
            if intent["style"] and style_of(b) == intent["style"]:
                extra.append(f"Teaches {STYLE_NAMES[intent['style']]}")
            if intent["era"] and b["year"]:
                extra.append(f"First published {b['year']}")
            out.append({**p, "reasons": (p["reasons"][:2] + extra)[:3]})
        bits = [x for x in (intent["length"], intent["era"], "beginner-friendly" if intent["beginner"] else None) if x]
        if intent["style"]:
            bits.append(f"teaching {STYLE_NAMES[intent['style']]}")
        fits = sum(self._fit(self.by_id[p["id"]], intent) >= 1 for p in out)
        said = (f"I picked {len(out)} books from what you have opened, saved and reserved here, "
                "leaving out the ones you already know.")
        if bits:   # wishes are a nudge, so say honestly how many really fit them
            said += f" {fits} of them are {' and '.join(bits)}; the rest are very close to your taste."
            if fits == len(out):
                said = said.split(" " + str(fits) + " of them")[0] + f" All of them are {' and '.join(bits)}."
        return {"intent": intent, "topic": [], "picks": out, "said": said, "unclear": False}

    def _open_picks(self, prof: dict, k: int, exclude: set | None = None) -> list[dict]:
        """Fallback for unclear questions: well-loved books (or ones near the reader's taste), spread over shelves."""
        scored, seen = [], {}
        for i in sorted(self.ids, key=lambda i: -(self.quality[i] + (0.6 * cosine(prof, self.vec[i]) if prof else 0))):
            if exclude and i in exclude:
                continue
            shelf = self.by_id[i]["shelf"]
            if seen.get(shelf, 0) < 1:
                seen[shelf] = seen.get(shelf, 0) + 1
                scored.append(i)
            if len(scored) == k:
                break
        out = []
        for i in scored:
            b = self.by_id[i]
            taste = cosine(prof, self.vec[i]) if prof else 0.0
            why = ["Close to books you liked"] if taste > 0.15 else []
            why.append(f"Rated {b['rating']:.1f} by {b['ratings']:,} readers")
            out.append({"id": i, "reasons": why, "parts": {"taste": round(taste, 3), "together": 0.0, "quality": round(max(0.0, self.quality[i]), 3), "match": 0.0}})
        return out

    def _say(self, intent, topic, picks) -> str:
        if not picks:
            return "Nothing on our shelves fits that yet. Try a subject, an author, or a book you liked."
        bits = []
        if intent["length"]:
            bits.append(intent["length"])
        if intent["era"]:
            bits.append(intent["era"])
        if intent["beginner"]:
            bits.append("beginner-friendly")
        what = f" about {' '.join('AI' if t == 'ai' else t for t in topic[:4])}" if topic else ""
        lead = f"for someone who liked {intent['like']}" if intent["like"] else f"{' and '.join(bits) + ' ' if bits else ''}books{what}"
        if intent.get("style"):
            lead += (" and" if intent["like"] else " for someone who") + f" learns {STYLE_NAMES[intent['style']]}"
        if intent.get("mine"):
            lead += " that fit your taste"
        avoid = f", leaving out {', '.join(intent['avoid'])}" if intent["avoid"] else ""
        return f"I picked {len(picks)} {lead}{avoid}, mixing close matches with a few you might not find on your own."

    # ---------- tuning and evaluation on held-out simulated loans ----------
    def _components(self, hist: list) -> dict:
        seen = set(hist)
        prof = self.profile([{"id": i, "kind": "view"} for i in hist])
        seeds = {i: 1.0 for i in hist[-20:]}
        return {i: (cosine(prof, self.vec[i]), min(1.0, self._cf_from(seeds, i) * 3), self.quality[i])
                for i in self.ids if i not in seen}

    def _rank(self, comp: dict, w: dict, k: int) -> list:
        scored = [(w["taste"] * a + w["together"] * b + w["quality"] * c, i) for i, (a, b, c) in comp.items()]
        if w.get("lam", 1) >= 1:
            return [i for _, i in sorted(scored, reverse=True)[:k]]
        return self._mmr(scored, k, w["lam"])

    def _split(self, users: list, cut: int):
        """cut=2: hide the second-to-last loan (validation); cut=1: hide the last loan (test)."""
        train = [h[:-cut] for h in users]
        targets = [h[-cut] for h in users]
        self._fit_cf(train)
        return targets, [self._components(h) for h in train]

    def evaluate(self, k: int = 10) -> dict:
        """Tune the hybrid's weights on a validation split, then report every method on a test split
        it never saw: each student's last loan is hidden and each method suggests k books."""
        users = [h for h in self.loans if len(h) > 4]
        gain = lambda lst, t: 1 / math.log2(lst.index(t) + 2) if t in lst else 0.0
        vt, vc = self._split(users, 2)
        grid = [{"taste": a, "together": b, "quality": c, "lam": 1.0}
                for a in (0.4, 0.55, 0.7) for b in (0.15, 0.3, 0.45) for c in (0.05, 0.15)]
        best = max(grid, key=lambda w: sum(gain(self._rank(c, w, k), t) for c, t in zip(vc, vt)))
        sample = list(zip(vc, vt))[:120]                  # diversity trade-off on a subset (MMR is slower)
        def ndcg_div(lam):
            w = dict(best, lam=lam)
            lists = [self._rank(c, w, k) for c, _ in sample]
            nd = sum(gain(l, t) for l, (_, t) in zip(lists, sample)) / len(sample)
            return nd + 0.04 * self._diversity(lists)
        best["lam"] = max((0.8, 0.88, 0.95), key=ndcg_div)
        tt, tc = self._split(users, 1)
        methods = {
            "popular": {"taste": 0, "together": 0, "quality": 1, "lam": 1.0},
            "content": {"taste": 1, "together": 0, "quality": 0, "lam": 1.0},
            "together": {"taste": 0, "together": 1, "quality": 0, "lam": 1.0},
            "hybrid": best,
        }
        res, lists_h = {}, []
        for name, w in methods.items():
            lists = [self._rank(c, w, k) for c in tc]
            if name == "hybrid":
                lists_h = lists
            res[name] = {"hit": round(sum(1 for l, t in zip(lists, tt) if t in l) / len(tt), 3),
                         "ndcg": round(sum(gain(l, t) for l, t in zip(lists, tt)) / len(tt), 3),
                         "diversity": round(self._diversity(lists[:120]), 3),
                         "coverage": round(len({i for l in lists for i in l}) / len(self.ids), 3)}
        self._fit_cf(self.loans)
        self.w = best
        self.metrics = {"students": len(tt), "k": k, "weights": best, "methods": res,
                        "hit_rate": {n: r["hit"] for n, r in res.items()}, "ndcg": {n: r["ndcg"] for n, r in res.items()},
                        "coverage": res["hybrid"]["coverage"], "diversity": res["hybrid"]["diversity"]}
        if self._cache:
            data = json.loads(self._cache.read_text(encoding="utf-8"))
            data.update(weights=best, metrics=self.metrics)
            self._cache.write_text(json.dumps(data), encoding="utf-8")
        return self.metrics

    def _diversity(self, lists: list) -> float:
        div = []
        for l in lists:
            pairs = [(a, b) for x, a in enumerate(l) for b in l[x + 1:]]
            if pairs:
                div.append(1 - sum(self.content_sim(a, b) for a, b in pairs) / len(pairs))
        return sum(div) / max(1, len(div))


def _bisect(arr, x):
    lo, hi = 0, len(arr)
    while lo < hi:
        mid = (lo + hi) // 2
        if arr[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    return lo
