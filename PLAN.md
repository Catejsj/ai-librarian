# AI Librarian (Amber Stacks): plan

Teacher worksheet answers (the problem, test questions, algorithms): see [WORKSHEET.md](WORKSHEET.md). Back end explained in full (algorithms, reasons, alternatives): [BACKEND.md](BACKEND.md). Plain-words version for the team: [EXPLAINED.md](EXPLAINED.md).

Assignment: "Your task is to work on building an AI Librarian." The teacher wants an advanced
recommendation system (not only search), and a design that answers **what problem each part solves**.

## 1. The problems, and what answers each one
| # | Problem a library user has | What the app does about it | Where |
|---|---|---|---|
| P1 | "I don't know what I want to read." | **Ask the librarian** in plain words ("a short book about space, not too technical"). It reads topic, length, era, a book you liked and things to avoid, and says what it understood | home + results |
| P2 | "I know roughly, but not the exact title or spelling." | Instant search with BM25 ranking, prefix matching and one-typo tolerance ("dystpia" still works) | search bar |
| P3 | "Search gives me 200 results. Which are good?" | Results ranked by match plus a quality prior (Bayesian-averaged ratings and reader counts from Open Library); filters for shelf, length, era, availability | catalog |
| P4 | "What should *I* read next?" | **Picked for you**: a taste profile from what you open, save and reserve, matched against every book, blended with "students who borrowed this also borrowed" | home |
| P5 | "Recommendations always show the same kind of book." | Diversity re-ranking (Maximal Marginal Relevance) and a **Something different** row from shelves you haven't touched | home |
| P6 | "Why should I trust a recommendation?" | Every pick says **why** in one line and can show its score breakdown (taste, borrowed together, quality) | everywhere |
| P7 | "I'm new, the system knows nothing about me." (cold start) | Pick three books you enjoyed from a varied set; recommendations appear immediately | home |
| P8 | "Is it in? Where? Can I read it now?" | Copies in the library, reserve for students, and a **Read or borrow online** link when the Internet Archive has a copy | book page |
| P9 | "I can't read this comfortably." | Contrast-checked colours (WCAG AA or better for all text), dark mode, keyboard use, reduced motion | everywhere |
| P10 | "I learn better by doing / with stories / with pictures." | **Learning style**: each book is tagged by how it teaches (stories, by doing, with pictures, big ideas). Say "by doing" or "with pictures" in a question and matching books get a boost, never a hard filter | Ask + book page |
| P11 | "It says it's in, but where do I actually walk?" | **Where to find it**: call number (Dewey class + author), floor, aisle, bay and shelf row, with a small bay map (demo floor plan) | book page + Ask |
| P12 | "My question was vague, and I got nothing." | Unclear or misspelled questions still get well-loved books from different shelves, plus a line saying what to add to narrow it | Ask |

## 2. Data
Real books: about 500 works on 16 shelves from **Open Library** (the Internet Archive's catalog),
fetched once by `tools/fetch_catalog.py` and cached in `data/raw/`, so the app runs offline except
for cover images. Per book: title, author, year, subjects, description, pages, average rating and
count, readers, cover, Internet Archive copy and its access level.

Demo-only (labelled in the app): library copies and reservations, and the borrowing history of
260 **simulated** students that powers "students who borrowed this also borrowed". No real
student data exists for a school demo; the simulation follows reader tastes over the real books.

## 3. The recommendation system (`recsys.py`, pure Python)
1. **Index:** every book becomes weighted terms (title x3, author x2, subjects x2.2, shelf x1.6,
   blurb x1), stemmed.
2. **Search:** BM25 with prefix and typo expansion, plus a small quality prior.
3. **Content similarity:** TF-IDF vectors over subjects, shelf and blurb; cosine similarity; the
   40 nearest neighbours of every book are precomputed (`data/model.json`).
4. **Collaborative signal:** item-to-item cosine over co-borrowing in the simulated loans.
5. **Quality prior:** Bayesian average rating (pulls books with few ratings toward the mean) and
   log reader counts.
6. **Taste profile:** sum of the vectors of books you viewed (x1), picked or saved (x3) and reserved
   (x4), newest counting most (decay 0.93 per step); "not for me" subtracts.
7. **Hybrid score:** 0.55 taste + 0.25 borrowed-together + 0.20 quality.
8. **Diversity:** MMR re-ranking, lambda 0.72, so a list isn't ten copies of one book.
9. **Ask:** parse intent (topic words mapped to catalog subjects, length, era, "like X", "not Y"),
   retrieve, filter, score, MMR, and explain each pick from the book's own facts.
10. **Evaluation:** leave-one-out on the simulated loans: hide each student's last loan, ask each
    method for 10 books, count how often it comes back (hit rate, NDCG), plus catalog coverage and
    list diversity. Shown on the How it works page. Because the loans are simulated, these numbers
    show that the pipeline works and how the methods compare; they are not real-world accuracy.

## 4. Colour (colour theory, checked)
- **60-30-10:** Ivory `#F4EEE6` is the 60% field, Ink `#2B2A28` the 30% (text, dark panels), Amber
  `#B9531E` the 10% for actions. All from our moodboard.
- **Analogous warm base** (amber 21 deg, apricot 28 deg, ivory 34 deg, ink 40 deg on the colour wheel)
  feels like paper and old wood: a library.
- **One complementary accent:** deep teal `#2E5E63` (hue 186 deg, about opposite amber), used only
  for the librarian's reasoning (the "why" lines and score bars), so the AI's voice is told apart
  from the library's actions at a glance.
- **Measured contrast (WCAG 2.x):** Ink on Ivory 12.4 (AAA); muted text `#6B655E` 5.0 (AA; the old
  `#77716A` failed at 4.2); amber links darkened to `#9C4417` 5.6 (AA; amber `#B9531E` as text failed
  at 4.2, so it is kept for buttons, where ivory on amber is 4.6, AA); teal on Ivory 6.3 (AA). Dark
  mode: Apricot on Ink 7.1 (AAA), muted `#A79F95` 6.2, teal `#7FB3B5` 6.9.

## 5. Design
**Effects, each with a job:** a slow wall of real covers behind the search (shows the collection
is real); the cover morphs from the list into the book page (keeps your place); the book page takes
its colours from its own cover (each book feels distinct); a 3D book that tilts with the pointer;
the librarian's answer types out with what it understood shown as chips (makes the reasoning visible).

## 6. Run
```bash
cd ~/Desktop/school/ai-librarian && ./run
```
Starts the server on a free port and opens the browser. Rebuild the catalog with
`.venv/bin/python tools/fetch_catalog.py` (uses the cache; add `--offline` to never touch the network).
