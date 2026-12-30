# AI Librarian: worksheet answers

Answers to the teacher's worksheet, written from the app as it is now. Every "what it says now"
line below was copied from a real run of the librarian (`recsys.py`, `Library.ask`).
Re-run the questions and update this file each time the librarian changes.
For the whole project in plain words, see [EXPLAINED.md](EXPLAINED.md).

The teacher's four focus points and where each lives in the app:

| Focus point | What the app does | Where to see it |
|---|---|---|
| Recommendation system | Hybrid recommender: your taste profile + "students who borrowed this also borrowed" + book quality, spread out so it is not one kind of book | Home "Picked for you", book page "Close in theme", How it works page |
| Page information | Each book page shows cover, author, year, subjects, description, rating, readers, pages, copies in the library, how it teaches, and where it is | Book page |
| Match learning style | Each book is tagged by how it teaches: through stories, by doing, with pictures, or through big ideas. Ask "by doing" and those books move up | Ask answer chips, book page "Teaches" |
| Where exactly to find the book | Call number, floor, aisle, bay and shelf row, with a small bay map | Book page "Where to find it", every Ask pick |

---

## 1. Who will use the librarian, and what problem does it solve?

**One person:** Lina, a first-year student. It is Sunday night. Her teacher said "read something
about how AI works" for Monday. She opens the library catalog, types "artificial intelligence"
and gets a long list of thick textbooks sorted by title. She does not know which one is easy,
which one is in the library, or where it is on the shelf. She gives up and watches a video instead.

**The moment she opens our librarian:** she types *"explain AI without maths for a beginner"*.
The librarian shows what it understood (Topic: AI, Level: beginner-friendly) and gives six books
with one reason each, such as "About artificial intelligence, machine learning". She opens
The Master Algorithm and sees that one copy is in, at 006.3 DOM, second floor, aisle R, bay 1.

**The problems it solves:**
1. "I don't know what to read." Ask in normal words.
2. "I don't know the exact title or spelling." Instant search that forgives typos.
3. "Too many results. Which are good?" Ranking by match and by what real readers rated.
4. "What should I read next?" Recommendations that learn from what you open, save and reserve.
5. "Recommendations are always the same kind of book." Picks are spread across topics.
6. "Why this book?" Every pick says why.
7. "I learn in a certain way." Learning-style matching.
8. "Is it in, and where is it?" Copies, reserve, call number and exact shelf.

## 2. What should a good librarian be able to help you with?

A good librarian should be able to help me with:
1. Finding a book when I only half-remember the title, the author or the topic.
2. Suggesting what to read next, based on what I already liked, and saying why.
3. Matching a book to me: my level (beginner or not), how much time I have (short or long), and how I like to learn.
4. Telling me if the book is in, and exactly where to find it on the shelves (or where to read it online).

## 3. How could we build a librarian to do those things?

| Need | How we built it |
|---|---|
| Find books using keywords | BM25 search over title, author, subjects, shelf and description, with typo tolerance and prefix matching |
| Check book availability | Each book has copies in the library (demo numbers), students can reserve or join a waiting list, and books with an Internet Archive copy get a "Read online" or "Borrow online" link |
| Find books by category, length and era | Catalog filters (16 shelves, short / medium / long, classic / modern / recent, available now, rated 4+). Ask also understands "short", "not too long", "classic", "recent" |
| Book recommendation | Hybrid recommender: taste profile (content similarity) + borrowed-together (collaborative filtering) + quality, then diversity re-ranking. Tuned and tested on held-out data |
| Match learning style | Every book is tagged by how it teaches; asking "by doing", "with pictures", "through stories" or "theory" boosts matching books |
| Where to find the book | Call number in the Dewey style (class number + first 3 letters of the author's surname), plus floor, aisle, bay and shelf |

## 4. Test questions

"Is it right?" uses three levels: **right**, **partly right**, **wrong**.

| # | Question | A good answer | What it says now | Is it right? |
|---|---|---|---|---|
| 1 | "explain AI without maths for a beginner" | Popular, non-technical AI books, no textbooks | Understood: Topic AI, beginner-friendly. Picks: The Master Algorithm, The Alignment Problem, Atlas of AI, AI Superpowers, The Coming Wave, Our Final Invention | **Right.** All six are popular AI books. (Before EmbeddingGemma, "Ontology of Differentiation" and "Ultralearning" were in the list; they are gone now) |
| 2 | "something like 1984 but not too long" | Short dystopian novels: Fahrenheit 451, Brave New World, The Giver | Understood: Like 1984, Length short. Picks: Fahrenheit 451 (190 p), The Time Machine (120 p), Brave New World (237 p), The Giver (200 p), La Nuit (135 p), Gorin no sho (125 p) | **Partly right.** First four are right and all are short. "Gorin no sho" (a martial-arts book) is off-theme |
| 3 | "I want to learn python by doing projects" | Practical Python books | Understood: Topic python, Learns by doing. Picks: Learning Python, The C Programming Language, The Pragmatic Programmer, SICP, Fluent Python, Software Engineering | **Partly right.** All are hands-on programming books, but only two are about Python. The catalog has few Python books, so it fills with close programming books |
| 4 | "a short classic detective story" | Sherlock Holmes, Poe, Agatha Christie | Understood: Topic detective, short, classic, Learns through stories. Picks: The Case-Book of Sherlock Holmes, A Study in Scarlet, The Murders in the Rue Morgue (42 p), The Sign of Four, Memoirs of Sherlock Holmes, The Murder of Roger Ackroyd | **Right** |
| 5 | "a scary book for a rainy night" | Horror novels | Also searched: dark, darkness, fear, terrifying. Picks: Dr Jekyll and Mr Hyde, The Wisdom of Insecurity, Twilight, Tuesdays with Morrie, Skeleton Crew, Misery | **Partly right.** Worse than before EmbeddingGemma (it was 6 horror books). "night" matches "Nightline" in the Tuesdays with Morrie blurb, and "fear" brings in a self-help book. See section 11 |
| 6 | "how does money and investing work" | Beginner investing books | Picks: The Intelligent Investor, A Random Walk Down Wall Street, Rich Dad's Guide to Investing, The Millionaire Next Door, The Simple Path to Wealth, Money (Tony Robbins) | **Right.** The Intelligent Investor is heavy for a beginner, but it is the classic answer |
| 7 | "I love books like The Hobbit" | Other fantasy adventures | Understood: Like The Hobbit. Picks: The Lord of the Rings, The Fellowship of the Ring, Eragon, Harry Potter and the Prisoner of Azkaban, Six of Crows, The BFG | **Right** |
| 8 | "books about the universe with pictures" | Illustrated astronomy books, or say honestly that there are none | Picks: Astrophysics for People in a Hurry, Cosmos, A Brief History of Time, Principia, La Poetica. It says: "None of our books on this teach with pictures, so these are the closest matches instead." | **Partly right.** Honest about the missing style, and the first three are good. Principia and La Poetica are too old and too hard |
| 9 | "good book" (unclear) | Popular books across subjects, and a request for more detail | "That is a wide-open question. Here are the most-loved books across different shelves. Tell me a subject, a mood, a length or a book you enjoyed and I will narrow it down." Picks: Harry Potter, 1984, Le Petit Prince, A Child Called "It", The 48 Laws of Power, As a Man Thinketh | **Right** |
| 10 | "asdfgh" (nonsense) | Say it did not understand, still offer something | "I could not match "asdfgh" to anything on our shelves..." then the same popular picks | **Right** |
| 11 | search: "dystpia" (typo) | Dystopian books | The Time Machine, The Giver, Brave New World, Divergent | **Right** |
| 12 | "what should I read next" (after saving The Hobbit and Eragon, opening The Lord of the Rings) | Fantasy close to those, not the books already saved | Using: your saved and opened books. Picks: The Fellowship of the Ring, Six of Crows, The Lion the Witch and the Wardrobe, Fire & Blood, Harry Potter and the Prisoner of Azkaban, Alice's Adventures in Wonderland. Each says why, e.g. "Shares elves and dwarves with The Hobbit, often borrowed with The Hobbit" | **Right.** (Before the fix it searched for the word "next" and gave The Millionaire Next Door) |
| 13 | "recommend me something based on what I like" (new guest, nothing saved) | Say honestly it does not know your taste yet | "I do not know your taste yet. Open, save or reserve a few books, or tell me a book you enjoyed, and I will pick for you." Then well-loved books from different shelves | **Right.** (Before the fix it searched for the word "based") |
| 14 | "a short book I would like" (same fantasy history) | Short fantasy | The Lion the Witch and the Wardrobe (186 p), The Fellowship of the Ring (492 p), Alice in Wonderland (133 p), The BFG (208 p), The Lost World (238 p), Manifest (188 p). It says "5 of them are short; the rest are very close to your taste" | **Partly right.** Short is a nudge, not a filter, so one long book stays; the answer says so |

**Changes made because of these tests (logged so far):**
- "not too long" used to be read as "long". Fixed: it is now rewritten to "short" before parsing.
- "I like stories about real people" was read as "a book like *stories about...*". Fixed: "I like / I love" is now treated as a wish, and "real people" means biography.
- "good book" used to return nothing. Fixed: unclear questions now get a fallback list and a hint.
- The Intelligent Investor was on the History shelf because of how the search found it. Fixed: every book's home shelf is now chosen from its own subjects.
- "based on what I like", "what should I read next" and "more like the ones I saved" were searched as words ("based", "next", a book called *Save Me an Orange*). Fixed: these phrases now mean "use my history" (tests 12 to 14).
- After adding EmbeddingGemma, "asdfgh" got fake matches and "scary" counted "fear" three times. Fixed (section 10). Test 5 is still worse than before (section 11).

## 5. Which books are we testing with, and how do we keep them varied?

**511 real books** from Open Library, the catalog of the Internet Archive. They are not made up.
Titles, authors, subjects, descriptions, pages, ratings and covers all come from Open Library.

How we keep them varied, like a real library:
- **16 shelves, about 32 books each:** Classics, Science Fiction, Fantasy, Mystery, Poetry,
  Biography, History, Psychology, Philosophy, Self-Improvement, Economics, Business, Mathematics,
  Science, Programming, Artificial Intelligence. 158 fiction and 353 non-fiction.
- **Ages:** first published from the 1200s to 2025. 57 before 1900, 222 from 1900 to 1999, 230 since 2000.
- **Lengths:** 28 to 1,968 pages (middle book: 325). 103 books are 200 pages or less, 127 are over 500.
- **411 different authors**, so no author fills a shelf.
- **Popular and less popular:** each shelf takes the most-read books but skips books with fewer
  than 3 ratings, so the quality numbers mean something.
- **Learning styles:** 212 teach through stories, 173 through big ideas, 106 by doing, 20 with pictures.
- **Cleaning:** books without a cover or author are skipped, titles not in Latin script are
  skipped, and subject tags in other languages are removed.

Not real (labelled as demo in the app): the number of copies, reservations, the floor plan, and the
borrowing history of 260 simulated students used for "students who borrowed this also borrowed".

## 6. What searching algorithm do we use, and why?

**BM25**, the ranking formula used by real search engines such as Elasticsearch and Lucene, applied
field by field (title counts 3x, author 2x, subjects 2.2x, shelf 1.6x, description 1x).

How it works, in plain words: a book scores higher when the search word appears in it often,
when that word is rare across the whole library (so "dragons" matters more than "book"), and the
score does not keep growing just because a description is long.

Extra steps around it:
- **Stemming:** "investing", "investment" and "invest" match each other.
- **Prefix matching:** "philos" finds philosophy while you are still typing.
- **One-typo tolerance:** "dystpia" finds dystopia.
- **Everyday words:** "money" also searches finance, investing, wealth; "scary" also searches horror.

**Why BM25 and not something else:**
- It is fast enough to update on every key press for 511 books, with no server or GPU.
- It is explainable: we can say which words matched, so every pick can show a reason.
- A big AI model could guess books that do not exist in our library. BM25 can only return books
  we really have.
- It needs no new packages. Everything is written in plain Python.

## 7. When many books match, how does it decide which to show first?

Each book gets a score made of parts, and every part is shown under "How I scored it":

**For a question (Ask):**
`score = fit x (0.62 x match + 0.23 x quality + 0.15 x your taste)`
- **match:** the BM25 score, or how close it is to the book you named ("like 1984").
- **quality:** a Bayesian-average rating plus how many people read it, so a book with one
  5-star rating does not beat a book with 4.3 stars from 400 readers.
- **your taste:** how close it is to books you opened, saved or reserved.
- **fit:** lowers books that break what you asked for: too long when you said short, too modern
  when you said classic, a 600-page textbook when you said beginner, or the wrong learning style
  (a gentle x0.7, never a hard filter).

**For recommendations (home page):**
`score = 0.55 x taste + 0.15 x borrowed together + 0.05 x quality` (weights chosen by testing, see below)

**Then diversity re-ranking (MMR, Maximal Marginal Relevance):** after the best book is picked, each
next pick must be good *and* different from the ones already chosen. This stops the list from being
six Harry Potter books.

**How we know it works:** we hid each simulated student's last borrowed book and checked whether
each method put it in the top 10.

| Method | Finds the hidden book (hit rate @10) | Share of catalog it ever recommends |
|---|---|---|
| Most popular | 5.4% | 2.5% |
| Content only (taste) | 25.0% | 79.3% |
| Borrowed together only | 11.5% | 94.3% |
| **Hybrid (ours)** | 21.5% | 80.8% |

Honest reading: the simulated students choose books by theme, which gives "content only" an edge
here. We keep the hybrid because it also learns from borrowing patterns, reaches more of the catalog
and gives more varied lists. With real loan records this comparison should be run again.

## 8. What does it do when the question is unclear?

1. **It shows what it understood** as chips (Topic, Length, Era, Level, Learns, Like, Avoid), so the
   student can see a wrong guess straight away.
2. **Fixes common phrasing first:** "not too long" becomes short, "without maths" becomes beginner,
   "I like ..." is a wish and not a book title.
3. **Typos and partial words still match** (one-typo tolerance and prefixes).
4. **If nothing matches** ("good book", "asdfgh"): it says so in plain words, shows well-loved books
   from different shelves (or books close to your taste if you have used the app), and tells you
   what to add: a subject, a mood, a length or a book you enjoyed.
5. **If the style you asked for does not exist on that topic** (no picture books about the
   universe), it says so instead of pretending.
6. **If you ask about your own taste** ("what should I read next", "based on what I like") but have
   not opened or saved anything yet, it says it does not know your taste yet and asks you to save a
   few books or name one you enjoyed.
7. **It never invents books.** Every pick comes from the 511 books in the catalog.

---

## 9. What did your team and your mentor discuss?

Our mentor told us to use an embedding model, **EmbeddingGemma** (Google), and to compare books with
**k-nearest neighbours**. The main point was that we must be able to explain **how our librarian
compares things**: a question with a book, and a book with another book. Do we compare by words or by
sentences? When we tried to answer, we found we did not know our own architecture well enough to
explain it clearly.

As a team we chose to compare **word by word** and not by whole sentences. Sentence embeddings
(turning a whole question or a whole description into one vector) felt like overkill for our
librarian. Word by word keeps every step explainable: we can show exactly which words matched and why.

**How we compare things, so we can explain it:**

| What is compared | How | Algorithm |
|---|---|---|
| A question with a book | Count the question's words in the book's title, subjects, author, shelf and description, with rare words counting more | BM25F (section 6) |
| A question word with other words | Each word is turned into a list of 256 numbers by EmbeddingGemma. Two words are close when their numbers point the same way. Up to 4 closest catalog words join the search with a lower weight: "spooky" brings in haunted, paranormal, occultism | Cosine similarity + **k-nearest neighbours** (k = 4) over 4,930 catalog words |
| A book with another book | Each book is a list of its important words and subjects with weights; two books are close when they share rare important words | TF-IDF + cosine + **k-nearest neighbours** (k = 40 per book) |

The kNN idea is the same everywhere: measure the distance between two things with cosine similarity,
then keep the k closest. What changes is *what* is being compared: words (EmbeddingGemma vectors) or
books (TF-IDF word lists).

## 10. What did you change because of it, and what happened?

**What we changed:**
1. **Added EmbeddingGemma, word by word.** `tools/embed_words.py` gives every word in the catalog
   (every subject word, plus description words found in 2 or more books: 4,930 words) a vector from
   EmbeddingGemma, run locally through Ollama (about 1 minute). We keep the first 256 of its 768
   numbers; the model is trained so the shorter version still works (Matryoshka), and it makes the
   comparison 3 times faster.
2. **Question words now find their nearest words.** In `recsys.py` (class `WordSpace`), each word of a
   question is compared with every catalog word by cosine similarity. Up to 4 nearest words (similarity
   at least 0.45, one per word root) are added to the search with weight 0.8 x similarity. The
   student's own words keep weight 1, so they still count most.
3. **We kept the hand-written word list too.** The test below showed both together beat either alone.
   If Ollama is not running, the app still works: known words have stored vectors, and new words fall
   back to the list.
4. **The page shows the borrowed words** in an "Also searched" chip, so anyone can see why a book
   matched. This is how we can now explain the comparison.
5. **A fair test** (`tools/compare_expansion.py`): 20 questions in everyday words, each with the shelves
   a good answer should come from, decided before running. We score the share of the 6 picks that land
   on a right shelf (precision@6).

**Problems we found when we first turned it on, and fixed:**

| Problem | Example | Fix |
|---|---|---|
| Every word looked similar to every other word (unrelated pairs scored about 0.65) | Our similarity floor of 0.6 removed nothing | Subtract the average word vector from all words ("centering"). Unrelated words now score about 0 |
| A few words were "close" to everything (the *hubness* problem of nearest-neighbour search) | "title", "guan", "jia" were neighbours of "AI", "python", "scary" | Centering fixed this too |
| Nonsense got matches | "asdfgh" matched "asked", so the librarian stopped saying "I could not match that" | After centering the best match is 0.33, under the 0.45 floor, so it is ignored again |
| The same idea counted three times | "scary" added fear, feared, fearful, which all become "fear" | Keep only one word per root |

**What happened (same 20 questions for every method):**

| Method | Precision@6 | Questions with no answer | Time per question |
|---|---|---|---|
| Only the student's words | 49% | 0 of 20 | 4 ms |
| + hand-written word list | 66% | 0 of 20 | 6 ms |
| + EmbeddingGemma nearest words | 64% | 0 of 20 | 230 ms (mostly first-time Ollama calls) |
| **+ both (what the app uses now)** | **70%** | 0 of 20 | 61 ms |

- EmbeddingGemma alone is about as good as our hand-written list, but it works for **any** word, not
  just the 49 we typed.
- Compared with the word list alone, **8 questions got better** ("the human brain" 2 to 4 right;
  "spooky ghosts", "galaxies and stars", "funny books", "software engineering", "kings queens and
  empires", "feelings and emotions", "verses about love" each +1), **9 stayed the same**, and **3 got
  worse** ("a scary book for a rainy night" 3 to 1, "spaceships and aliens" 4 to 3, "stoic wisdom" 5
  to 4). In the worksheet table, test 1 ("AI without maths") went from partly right to right.
- The gain is small: 70% vs 66% is 5 more right books out of 120. We also chose the settings (4
  neighbours, floor 0.45) on these same 20 questions, so the real gain may be smaller.

## 11. What did not help, and what is still weak?

**What did not help:**
- **Our first hand-made catalog of 42 books.** Too small: every recommendation looked the same. We
  replaced it with 511 real books from Open Library.
- **Requiring every word of a question to match.** Normal questions like "AI without maths" returned
  nothing, because "without" and "maths" are not in any book. Ask now accepts a match on any word.
- **Counting every word when comparing books.** Words found in only one book (like a character's name)
  made all similarities tiny, and 1984's "similar books" were random. We now drop those words.
- **Adding borrowing history to content in the hybrid.** On our simulated loans, the hybrid did not
  beat "content only" on hit rate (21.5% vs 25.0%), because the simulated students were made to choose
  by content.
- **EmbeddingGemma straight out of the box.** Without centering, its similarity scores were useless for
  single words (everything about 0.65). More neighbours also made it worse: 8 neighbours scored 60%,
  6 scored 65%, 4 scored best.
- **EmbeddingGemma instead of the word list.** On its own it scored 64%, a little under the list (66%).
  Only the two together beat the list.

**What is still weak:**
- **Word by word cannot read phrases.** "a scary book for a rainy night" got worse: "night" matches the
  word "Nightline" in one blurb, and "fear" brings in a self-help book about fear. "keeps me up at night"
  is also read as separate words.
- **Some neighbours are in other languages or only look alike:** "money" brings geld and monnaie,
  "stars" brings "austen". They rarely hurt, but they look odd in the "Also searched" chip.
- **The settings were tuned on the test questions.** A fair next step is 20 new questions, tested once.
- **Slower:** a question now takes about 60 ms instead of 2 ms, and a never-seen word about 0.5 s the
  first time. Still fine for a person typing.
- **Reading questions uses hand-written rules,** so unusual phrasings are missed.
- **Borrowing history is simulated,** and the way it is simulated favours the content method.
- **Learning style comes from keywords,** and only 20 books were found that teach with pictures.
- **Some odd picks remain,** like Principia and La Poetica for "universe with pictures".

---

## How the back end works (one page)

Short version below. **Full explanation, with every algorithm, why we chose it, and what we did not do: [BACKEND.md](BACKEND.md).**

```
Open Library API ──> tools/fetch_catalog.py ──> data/books.json (511 real books)
                                                     │
                                                     v
                                     recsys.py  (Library class, pure Python)
                                     ├─ index: BM25 fields, stems, typo map
                                     ├─ content vectors: TF-IDF of subjects, themes, shelf, description
                                     ├─ neighbors: top 40 similar books per book (cached in data/model.json)
                                     ├─ simulated loans (260 students) -> "borrowed together" scores
                                     ├─ quality prior: Bayesian rating + readers
                                     ├─ ask(): parse intent -> BM25 -> fit -> score -> MMR -> reasons
                                     ├─ recommend(): taste + together + quality -> MMR
                                     └─ evaluate(): tune weights on validation, report on test
                                                     │
                                                     v
                             app.py  (Flask)  pages + JSON API, session = the reader's history
                             ├─ /api/search   instant search          ├─ /book/<id>  page information,
                             ├─ /api/ask      the librarian            │              learning style, location
                             ├─ /api/recommend  picked for you         ├─ /shelf      a student's reservations
                             ├─ /api/similar/<id>                      └─ /how        metrics and methods
                             └─ /api/event    view / save / not for me (updates your taste)
```

**What happens when Lina asks "explain AI without maths for a beginner":**
1. Flask receives the question at `/api/ask`.
2. The librarian rewrites "without maths" to "beginner", then finds the topic word "ai" and expands it
   to "artificial intelligence machine learning neural deep robots".
3. BM25 scores every book. Books that only mention AI in passing are dropped; a book must be on the
   topic by its subjects or score highly.
4. Each book gets a fit multiplier (beginner: non-fiction over 450 pages is halved), then the score
   from match, quality and taste.
5. MMR picks six that are good and different from each other.
6. Each pick gets reasons from its own data ("About artificial intelligence, machine learning"),
   its location, and its learning style. The answer sentence is written from what was understood.
7. If she opens or saves a book, `/api/event` records it, and her next recommendations change.

Full technical plan: [PLAN.md](PLAN.md). Code: `recsys.py` (librarian), `app.py` (web app).
