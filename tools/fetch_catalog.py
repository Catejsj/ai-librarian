"""Build data/books.json from Open Library (the Internet Archive's book catalog).

Every response is cached under data/raw/, so a rebuild never asks the network twice and the
finished app runs offline (only the cover images load from covers.openlibrary.org).

    .venv/bin/python tools/fetch_catalog.py            # fetch what is missing, then build
    .venv/bin/python tools/fetch_catalog.py --offline  # build from the cache only
"""

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
UA = "AmberStacksLibraryDemo/0.2 (school project; contact via repo)"
PER_SHELF = 32
PAUSE = 0.4                      # stay well under Open Library's polite rate

# (shelf name, Solr query). Non-fiction shelves exclude fiction so "psychology" means the science.
SHELVES = [
    ("Classics", 'subject:"classic literature"'),
    ("Science Fiction", 'subject:"science fiction"'),
    ("Fantasy", "subject:fantasy"),
    ("Mystery", 'subject:"detective and mystery stories"'),
    ("Poetry", "subject:poetry"),
    ("History", "subject:history -subject:fiction"),
    ("Biography", "subject:biography -subject:fiction"),
    ("Psychology", "subject:psychology -subject:fiction"),
    ("Philosophy", "subject:philosophy -subject:fiction"),
    ("Economics", "subject:economics -subject:fiction"),
    ("Business", "subject:business -subject:fiction"),
    ("Programming", 'subject:"computer programming"'),
    ("Artificial Intelligence", 'subject:"artificial intelligence" -subject:fiction'),
    ("Mathematics", "subject:mathematics -subject:fiction"),
    ("Science", "subject:science -subject:fiction -subject:\"science fiction\""),
    ("Self-Improvement", 'subject:"self-help techniques"'),
]
FIELDS = ("key,title,author_name,first_publish_year,cover_i,subject,ratings_average,ratings_count,"
          "want_to_read_count,already_read_count,currently_reading_count,number_of_pages_median,ia,"
          "ebook_access,language")


def get(url: str, cache: Path) -> dict:
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    if "--offline" in sys.argv:
        raise FileNotFoundError(cache)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(data), encoding="utf-8")
            time.sleep(PAUSE)
            return data
        except Exception as e:                      # network hiccup or 429: back off and retry
            wait = 2 ** attempt * 2
            print(f"  retry in {wait}s ({e})", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"gave up on {url}")


def clean_description(d) -> str:
    text = d.get("value", "") if isinstance(d, dict) else (d or "")
    text = re.split(r"\n\s*-{3,}|\n\s*\*\*?(Contains|Source|See also)", text)[0]
    text = re.sub(r"\[([^\]]+)\]\[\d+\]|\[([^\]]+)\]\([^)]+\)", lambda m: m.group(1) or m.group(2), text)
    text = re.sub(r"^\s*\[\d+\]:.*$", "", text, flags=re.M)
    text = re.sub(r"\(\s*source\s*\)|\([^)]*source[^)]*\)", "", text, flags=re.I)
    text = re.sub(r"[*_#>]+", "", text)
    text = re.sub(r"\s+", " ", text).strip().replace("—", ", ").replace("–", "-")
    if len(text) > 700:
        cut = text[:700]
        text = cut[: cut.rfind(". ") + 1] or cut
    return text


SUBJECT_NOISE = re.compile(r"(accessible book|protected daisy|in library|nyt:|open library|lending library|"
                           r"large type|reading level|juvenile|translations|^fiction$|^general$|staff picks|"
                           r"long now|internet archive|award|textbooks|spanish language|french language|"
                           r"\d{4}|[^\x00-\x7f])", re.I)


FOREIGN = re.compile(r"\b(apprentissage|automatique|kunstmatige|intelligentie|artificielle|kunstliche|inteligencia|"
                     r"aprendizaje|intelligenza|ficcion|novela|romans?|litterature|literatura|geschichte|historia|"
                     r"psicologia|psychologie|filosofia|philosophie|economia|okonomie|ciencia|wissenschaft|"
                     r"roman policier|fantastique|jeunesse|lingua|langue|sprache|ensayo|ensayos)\b", re.I)
GENERIC = re.compile(r"^(fiction|english fiction|american fiction|literature|novel|novels|classic literature|"
                     r"classics|large type books|english literature|american literature|readers|history and criticism|"
                     r"general|literary|literary fiction|adult|young adult|nonfiction|non-fiction|popular works)$", re.I)


def clean_subjects(subjects: list) -> list:
    parts = []
    for s in subjects or []:
        parts += [p for p in re.split(r"\s*(?:,|--|/)\s*", s) if p]
    out, seen = [], set()
    for s in parts:
        s = re.sub(r"\s*,\s*(fiction|general)$", "", s.strip(), flags=re.I).strip(" .")
        if not s or len(s) > 40 or SUBJECT_NOISE.search(s) or GENERIC.match(s) or FOREIGN.search(s):
            continue
        k = s.lower()
        if k not in seen:
            seen.add(k)
            out.append(s[0].upper() + s[1:])
    return out[:16]


# A book can turn up in several shelf searches (Solr matches loosely). Its home shelf is the one
# its own subjects agree with most, so The Intelligent Investor lives in Business, not History.
SHELF_WORDS = {
    "Classics": "classic classics literature", "Science Fiction": "science fiction dystopias dystopia space aliens robots time travel",
    "Fantasy": "fantasy magic wizards dragons elves fairy", "Mystery": "detective mystery crime murder horror thriller suspense",
    "Poetry": "poetry poems poets verse", "Biography": "biography autobiography memoir memoirs",
    "History": "history historical war civilization empire ancient", "Psychology": "psychology mind brain behavior cognitive",
    "Philosophy": "philosophy ethics metaphysics stoicism existentialism", "Economics": "economics economy capitalism markets",
    "Business": "business investing investments investment securities stocks finance management entrepreneurship stock",
    "Programming": "programming software computer code python", "Mathematics": "mathematics mathematical algebra geometry calculus",
    "Science": "science physics cosmology astronomy biology evolution chemistry universe mechanics",
    "Self-Improvement": "self-help success habits motivation personal development",
    "Artificial Intelligence": "artificial intelligence machine learning neural",
}


def home_shelf(subjects: list[str], found_in: list[str]) -> str:
    words = set(re.findall(r"[a-z-]+", " ".join(subjects).lower()))
    def score(shelf):
        return len(words & set(SHELF_WORDS.get(shelf, "").split())) + (0.5 if shelf in found_in else 0)
    best = max(SHELF_WORDS, key=score)
    return best if score(best) >= 2.5 and score(best) > score(found_in[0]) + 1 else found_in[0]


def main():
    books, order = {}, []
    for shelf, query in SHELVES:
        q = urllib.parse.urlencode({"q": query + " language:eng", "fields": FIELDS, "sort": "readinglog", "limit": 120})
        res = get(f"https://openlibrary.org/search.json?{q}", RAW / "search" / f"{shelf}.json")
        taken = 0
        for doc in res.get("docs", []):
            if taken >= PER_SHELF:
                break
            if not doc.get("cover_i") or not doc.get("author_name") or (doc.get("ratings_count") or 0) < 3:
                continue
            if re.search(r"[^\x00-\x7f\u00c0-\u024f\u2018-\u201d]", doc["title"]):   # titles not in Latin script
                continue
            wid = doc["key"].split("/")[-1]
            if wid in books:
                books[wid]["shelves"].append(shelf)
                continue
            books[wid] = {"doc": doc, "shelf": shelf, "shelves": [shelf]}
            order.append(wid)
            taken += 1
        print(f"{shelf:24s} {taken} books", flush=True)

    print(f"fetching descriptions for {len(order)} works", flush=True)
    out = []
    for n, wid in enumerate(order, 1):
        try:
            work = get(f"https://openlibrary.org/works/{wid}.json", RAW / "works" / f"{wid}.json")
        except FileNotFoundError:
            work = {}
        if n % 40 == 0:
            print(f"  {n}/{len(order)}", flush=True)
        b, doc = books[wid], books[wid]["doc"]
        desc = clean_description(work.get("description"))
        subjects = clean_subjects((doc.get("subject") or []) + (work.get("subjects") or []))
        out.append({
            "id": wid,
            "title": doc["title"].strip(),
            "author": ", ".join(doc["author_name"][:2]),
            "year": doc.get("first_publish_year"),
            "shelf": home_shelf(subjects, b["shelves"]),
            "shelves": b["shelves"],
            "subjects": subjects,
            "description": desc,
            "pages": doc.get("number_of_pages_median"),
            "rating": round(doc.get("ratings_average") or 0, 2),
            "ratings": doc.get("ratings_count") or 0,
            "readers": (doc.get("already_read_count") or 0) + (doc.get("currently_reading_count") or 0),
            "wants": doc.get("want_to_read_count") or 0,
            "cover": doc["cover_i"],
            "ia": (doc.get("ia") or [None])[0],
            "access": doc.get("ebook_access") or "no_ebook",
        })
    (ROOT / "data" / "books.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote data/books.json: {len(out)} books, {sum(1 for b in out if b['description'])} with descriptions")


if __name__ == "__main__":
    main()
