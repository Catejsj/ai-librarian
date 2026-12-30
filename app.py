"""AI Librarian (Amber Stacks): Flask app.

Flask serves the pages and a small JSON API; the thinking happens in recsys.py.
Books are real (Open Library / Internet Archive, built by tools/fetch_catalog.py).
Library copies, reservations and the borrowing history used for "students also borrowed"
are a demo and are labelled as such in the app.

Run and open the browser in one go:   ./run      (or: .venv/bin/python app.py)
"""

import hashlib
import json
import os
import socket
import sys
import threading
import webbrowser
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for

from recsys import STYLE_NAMES, Library, style_of

ROOT = Path(__file__).parent
BOOKS = json.loads((ROOT / "data" / "books.json").read_text(encoding="utf-8"))
LIB = Library(BOOKS, cache=ROOT / "data" / "model.json")
BY_ID = LIB.by_id
SHELVES = sorted({b["shelf"] for b in BOOKS})
LOAN_DAYS = 14
MAX_EVENTS = 40

app = Flask(__name__)
app.secret_key = os.environ.get("LIBRARIAN_SECRET", "demo-only-not-a-real-secret")


def copies(b: dict) -> tuple[int, int]:
    """Library copies are a demo: a stable number per book, some of them out on loan."""
    h = int(hashlib.md5(b["id"].encode()).hexdigest(), 16)
    total = 1 + h % 3
    return total, max(0, total - (h // 7) % 2 - (1 if h % 11 == 0 else 0))


# Demo floor plan: every shelf has a fixed place, like a real library map.
# Call numbers follow the Dewey idea (class number + first three letters of the author's surname).
PLACES = {
    "Classics": ("Ground floor", "A", "823"), "Science Fiction": ("Ground floor", "B", "813.0876"),
    "Fantasy": ("Ground floor", "C", "823.0876"), "Mystery": ("Ground floor", "D", "823.0872"),
    "Poetry": ("Ground floor", "E", "821"), "Biography": ("First floor", "F", "920"),
    "History": ("First floor", "G", "909"), "Psychology": ("First floor", "H", "150"),
    "Philosophy": ("First floor", "J", "100"), "Self-Improvement": ("First floor", "K", "158.1"),
    "Economics": ("Second floor", "L", "330"), "Business": ("Second floor", "M", "650"),
    "Mathematics": ("Second floor", "N", "510"), "Science": ("Second floor", "P", "500"),
    "Programming": ("Second floor", "Q", "005.1"), "Artificial Intelligence": ("Second floor", "R", "006.3"),
}


def locate(b: dict) -> dict:
    """Exact spot of the book: floor, aisle, bay (1-8 by author A-Z) and shelf row, plus a call number."""
    floor, aisle, dewey = PLACES.get(b["shelf"], ("Ground floor", "A", "000"))
    surname = (b["author"].split(",")[0].split()[-1] if b["author"] else "Zzz").upper()
    letter = surname[0] if surname[0].isalpha() else "Z"
    bay = 1 + min(7, (ord(letter) - 65) * 8 // 26)
    row = 1 + int(hashlib.md5(b["id"].encode()).hexdigest(), 16) % 5
    return {"floor": floor, "aisle": aisle, "bay": bay, "row": row, "call": f"{dewey} {surname[:3]}",
            "label": f"{floor}, aisle {aisle}, bay {bay}, shelf {row}"}


def cover(b: dict, size: str = "M") -> str:
    return f"https://covers.openlibrary.org/b/id/{b['cover']}-{size}.jpg"


def card(b: dict, extra: dict | None = None) -> dict:
    total, free = copies(b)
    out = {"id": b["id"], "title": b["title"], "author": b["author"], "year": b["year"], "shelf": b["shelf"],
           "cover": cover(b), "rating": b["rating"], "ratings": b["ratings"], "pages": b["pages"],
           "copies": total, "available": free, "where": locate(b)["label"], "style": STYLE_NAMES[style_of(b)]}
    if extra:
        out.update(extra)
    return out


def online(b: dict) -> dict | None:
    """Where to read it online. Only Internet Archive copies anyone can open or borrow."""
    if b["ia"] and b["access"] in ("public", "borrowable"):
        return {"url": f"https://archive.org/details/{b['ia']}", "label": "Read free online" if b["access"] == "public" else "Borrow online"}
    return None


def events() -> list:
    return session.get("events", [])


def log(book_id: str, kind: str):
    if book_id not in BY_ID:
        return
    ev = [e for e in events() if not (e["id"] == book_id and e["kind"] == kind)]
    ev.append({"id": book_id, "kind": kind})
    session["events"] = ev[-MAX_EVENTS:]


def signed_in(view):
    @wraps(view)
    def wrapper(*a, **k):
        if "role" not in session:
            return redirect(url_for("login", next=request.path))
        return view(*a, **k)
    return wrapper


@app.context_processor
def globals_():
    return {"role": session.get("role"), "student_id": session.get("student_id"), "shelves": SHELVES,
            "book_count": len(BOOKS), "cover": cover}


# ---------- pages ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    nxt = request.values.get("next") or url_for("home")
    if not nxt.startswith("/") or nxt.startswith("//"):
        nxt = url_for("home")
    if request.method == "POST":
        keep = session.get("events", [])
        if request.form.get("as") == "guest":
            session.clear()
            session.update(role="guest", events=keep)
            return redirect(nxt)
        sid = request.form.get("student_id", "").strip()
        if not sid or not request.form.get("password"):
            flash("Enter your student ID and password.")
            return render_template("login.html", next=nxt, student_id=sid, wall=wall()), 400
        session.clear()
        session.update(role="student", student_id=sid[:24], shelf=[], events=keep)
        return redirect(nxt)
    return render_template("login.html", next=nxt, student_id="", wall=wall())


def wall(n: int = 36) -> list:
    best = sorted(BOOKS, key=lambda b: -LIB.quality[b["id"]])
    return [card(b) for b in best[:n]]


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@signed_in
def home():
    ev = events()
    by_shelf = {s: [card(b) for b in sorted((b for b in BOOKS if b["shelf"] == s), key=lambda b: -LIB.quality[b["id"]])[:4]] for s in SHELVES}
    return render_template("home.html", has_taste=bool(ev), wall=wall(48), by_shelf=by_shelf)


@app.route("/search")
@signed_in
def search():
    return render_template("search.html", q=request.args.get("q", ""), mode=request.args.get("mode", "search"),
                           shelf=request.args.get("shelf", ""))


@app.route("/book/<book_id>")
@signed_in
def book(book_id):
    b = BY_ID.get(book_id) or abort(404)
    log(book_id, "view")
    total, free = copies(b)
    reserved = any(r["id"] == book_id for r in session.get("shelf", []))
    saved = any(e["id"] == book_id and e["kind"] == "save" for e in events())
    return render_template("book.html", b=b, total=total, free=free - (1 if reserved else 0), reserved=reserved,
                           saved=saved, online=online(b), big=cover(b, "L"), where=locate(b),
                           style=STYLE_NAMES[style_of(b)])


@app.post("/book/<book_id>/reserve")
@signed_in
def reserve(book_id):
    b = BY_ID.get(book_id) or abort(404)
    if session.get("role") != "student":
        flash("Sign in as a student to reserve books.")
        return redirect(url_for("login", next=url_for("book", book_id=book_id)))
    shelf = session.get("shelf", [])
    if not any(r["id"] == book_id for r in shelf):
        if copies(b)[1] == 0:
            flash("All copies are out. You're on the waiting list.")
        else:
            flash(f"Reserved. It waits for you at the front desk for {LOAN_DAYS} days.")
        shelf.append({"id": book_id, "due": (date.today() + timedelta(days=LOAN_DAYS)).isoformat()})
        session["shelf"] = shelf
        log(book_id, "reserve")
    return redirect(url_for("book", book_id=book_id))


@app.post("/book/<book_id>/return")
@signed_in
def give_back(book_id):
    session["shelf"] = [r for r in session.get("shelf", []) if r["id"] != book_id]
    flash("Removed from your shelf.")
    return redirect(request.form.get("back") or url_for("shelf"))


@app.route("/shelf")
@signed_in
def shelf():
    if session.get("role") != "student":
        flash("Sign in as a student to keep a shelf.")
        return redirect(url_for("login", next="/shelf"))
    items = [{"book": card(BY_ID[r["id"]]), "due": date.fromisoformat(r["due"])}
             for r in session.get("shelf", []) if r["id"] in BY_ID]
    saved = [card(BY_ID[e["id"]]) for e in reversed(events()) if e["kind"] == "save" and e["id"] in BY_ID]
    return render_template("shelf.html", items=items, saved=saved, today=date.today())


@app.route("/how")
@signed_in
def how():
    return render_template("how.html", metrics=LIB.metrics or LIB.evaluate(), students=len(LIB.loans),
                           loans=sum(len(h) for h in LIB.loans))


# ---------- API ----------
@app.get("/api/search")
def api_search():
    q = request.args.get("q", "").strip()
    shelf = request.args.get("shelf", "")
    if not q:
        pool = [b for b in BOOKS if not shelf or shelf in b["shelves"]]
        pool.sort(key=lambda b: -LIB.quality[b["id"]])
        return jsonify({"results": [card(b) for b in pool[:80]], "total": len(pool)})
    hits = LIB.search(q, 120)
    res = [card(BY_ID[h["id"]], {"match": h["score"]}) for h in hits if not shelf or shelf in BY_ID[h["id"]]["shelves"]]
    return jsonify({"results": res, "total": len(res)})


@app.get("/api/ask")
def api_ask():
    q = request.args.get("q", "").strip()[:300]
    ans = LIB.ask(q, events())
    picks = [card(BY_ID[p["id"]], {"reasons": p["reasons"], "parts": p["parts"]}) for p in ans["picks"]]
    return jsonify({"said": ans["said"], "intent": ans["intent"], "topic": ans["topic"], "picks": picks,
                    "unclear": ans.get("unclear", False)})


@app.get("/api/recommend")
def api_recommend():
    k = min(24, int(request.args.get("k", 12)))
    shelf = request.args.get("shelf") or None
    recs = LIB.recommend(events(), k, shelf=shelf)
    out = [card(BY_ID[r["id"]], {"reasons": r["reasons"], "parts": r["parts"]}) for r in recs]
    last = next((e for e in reversed(events()) if e["kind"] in ("view", "save", "reserve", "pick")), None)
    because = None
    if last:
        sims = LIB.similar(last["id"], 10)
        because = {"book": card(BY_ID[last["id"]]),
                   "items": [card(BY_ID[r["id"]], {"reasons": r["reasons"], "parts": r["parts"]}) for r in sims]}
    seen_shelves = {BY_ID[e["id"]]["shelf"] for e in events() if e["id"] in BY_ID}
    fresh = [b for b in BOOKS if b["shelf"] not in seen_shelves]
    fresh.sort(key=lambda b: -LIB.quality[b["id"]])
    different, used = [], set()
    for b in fresh:                       # one standout from each shelf you haven't touched
        if b["shelf"] not in used:
            used.add(b["shelf"])
            different.append(card(b, {"reasons": [f"Top-rated in {b['shelf']}, a shelf you haven't explored"]}))
    return jsonify({"forYou": out, "because": because, "different": different[:10], "personal": bool(events())})


@app.get("/api/similar/<book_id>")
def api_similar(book_id):
    if book_id not in BY_ID:
        abort(404)
    sims = LIB.similar(book_id, 10)
    also = sorted(LIB.cf.get(book_id, {}).items(), key=lambda x: -x[1])[:8]
    return jsonify({"similar": [card(BY_ID[r["id"]], {"reasons": r["reasons"], "parts": r["parts"]}) for r in sims],
                    "alsoBorrowed": [card(BY_ID[j], {"together": round(s, 3)}) for j, s in also]})


@app.get("/api/pickers")
def api_pickers():
    """Cold start: a varied set of well-known books, one or two per shelf, to pick from."""
    out = []
    for s in SHELVES:
        best = sorted((b for b in BOOKS if b["shelf"] == s), key=lambda b: -(b["readers"] + b["wants"]))[:1]
        out += [card(b) for b in best]
    return jsonify({"books": out})


@app.post("/api/event")
def api_event():
    data = request.get_json(silent=True) or {}
    kind = data.get("kind")
    if kind not in ("view", "save", "unsave", "pick", "dislike"):
        abort(400)
    if kind == "unsave":
        session["events"] = [e for e in events() if not (e["id"] == data.get("id") and e["kind"] == "save")]
    else:
        log(data.get("id", ""), kind)
    return jsonify({"ok": True, "events": len(events())})


@app.post("/api/reset")
def api_reset():
    session["events"] = []
    return jsonify({"ok": True})


@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404


def free_port(start: int = 5050) -> int:
    for port in range(start, start + 20):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


if __name__ == "__main__":
    port = int(os.environ.get("PORT") or free_port())
    url = f"http://127.0.0.1:{port}/"
    if "--no-open" not in sys.argv:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    print(f"\n  AI Librarian running at {url}  (Ctrl+C to stop)\n", flush=True)
    LIB.evaluate()
    app.run(port=port, debug=False)
