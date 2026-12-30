# AI Librarian: how the back end works, and why it is built this way

This document explains every part of the back end: **what it does, which algorithm it uses,
why we chose that algorithm, and what we chose not to do.** Each part starts from a problem
a library user has (P1 to P12 in [PLAN.md](PLAN.md)), because the design follows the problems.

Code: `tools/fetch_catalog.py` (data), `recsys.py` (the librarian's brain, class `Library`),
`app.py` (the Flask web app). Worksheet answers: [WORKSHEET.md](WORKSHEET.md). Plain-words version: [EXPLAINED.md](EXPLAINED.md).

---

## 0. The rules we set before writing any code

These five rules decided most of the design. When two options were possible, we took the one that
kept these rules.

| Rule | Why it matters for a librarian | What it ruled out |
|---|---|---|
| **1. Never invent a book.** Every answer must be a book the library really has. | A librarian that recommends a book you cannot find is worse than no librarian. | Letting a chatbot (LLM) write the answers: they can make up titles and authors. |
| **2. Explain every pick.** | Students trust a recommendation more when they see why (P6). Teachers can check it. | "Black box" models whose reasons cannot be read off. |
| **3. Fast enough to answer on every key press.** | Search that waits feels broken (P2). | Calling an outside AI service for each letter typed. |
| **4. Real data, and fake data clearly labelled.** | The teacher should be able to trust the numbers. | Making up a catalog by hand. |
| **5. No new packages beyond Flask; runs offline.** | Easy to install on any school computer, nothing to break, nothing to pay for. | numpy, scikit-learn, databases, search servers, API keys. (EmbeddingGemma runs in Ollama, a separate local program, and is optional: section 3b.) |

Because of rule 5, every algorithm below is written by hand in plain Python. This also means
every formula is visible in the code and can be explained line by line.

---

## Algorithms we use, at a glance

**In one sentence:** a hybrid recommender that combines content-based filtering (TF-IDF vectors and
nearest neighbours) with item-item collaborative filtering, with weights tuned on a validation split
and tested on held-out data. Search uses BM25F ranking, and MMR re-ranking keeps the lists varied.

There is one neural network: **EmbeddingGemma**, a ready-trained model from Google that we use to find
words with similar meanings (section 3b). We do not train it; we only ask it for word vectors once and
store them. Everything else is a classic, well-studied technique for search and recommendation, chosen
because it is fast, explainable and needs no extra packages (rules 0.2, 0.3, 0.5).

### Machine learning: learns from data

| Algorithm | Type | What it learns | Used for | Code | Section |
|---|---|---|---|---|---|
| **EmbeddingGemma word vectors + k-nearest neighbours** (k = 4) | Pre-trained neural embedding (transfer learning) + instance-based search | Which catalog words mean nearly the same as a question word ("spooky" -> haunted, paranormal) | Widening a question so it finds books that use other words | `WordSpace`, `expand_topic` | 3b |
| **TF-IDF vectors + cosine similarity** | Unsupervised, vector-space model | Each book's mix of topics, from its subjects, description, shelf and themes | Measuring how close two books are | `_index` | 4 |
| **k-nearest neighbours** (k = 40) | Instance-based learning | The 40 most similar books to each book | "Close in theme", "like 1984", candidates for Ask | `_content_neighbors`, `similar` | 4 |
| **Item-item collaborative filtering** | Unsupervised, learns from behaviour | Which books are borrowed together (cosine over 2,890 loans) | "Students who borrowed this also borrowed", part of "Picked for you" | `_fit_cf` | 5 |
| **Taste profile from feedback** (Rocchio method) | Online learning from user feedback | The reader's taste vector, updated on every view, save, reserve and "not for me", with older actions fading | "Picked for you", taste part of Ask | `profile` | 7 |
| **Hybrid weight tuning** | Hyperparameter search (grid search, 18 combinations) with a validation / test split | The best mix of taste, borrowed together and quality, and how much variety to add | Scoring "Picked for you" | `evaluate` | 8, 12 |
| **Bayesian average** | Statistical estimation (shrinkage towards the mean) | A fair rating for each book, so few votes count less | Quality score in every ranking | `_index` | 6 |

### Search and ranking algorithms (not learned)

| Algorithm | What it does | Code | Section |
|---|---|---|---|
| **BM25F** | Ranks books for a search, by field (title 3x, subjects 2.2x, author 2x, shelf 1.6x, description 1x) | `bm25` | 3 |
| **Stemming, prefix matching, edit distance 1** | Matches word forms, half-typed words and one typo | `stem`, `expand`, `within_one` | 3 |
| **MMR** (Maximal Marginal Relevance) | Re-ranks a list so each next book is good *and* different from those already chosen | `_mmr` | 8 |
| **Weighted hybrid scoring** | Combines match, taste, borrowed together and quality into one score | `recommend`, `ask` | 8, 9 |

### Evaluation methods (standard ML practice)

| Method | Purpose | Section |
|---|---|---|
| **Leave-last-out split** (validation = second-to-last loan, test = last loan) | Test on books the model never saw while tuning | 12 |
| **Hit rate @10, NDCG @10** | Does the hidden book appear in the top 10, and how high | 12 |
| **Coverage, diversity** | Does it use the whole catalog, and are lists varied | 12 |
| **Baselines** (most popular, content only, borrowed together only) | Proves the methods do better than the simplest answer | 12 |

### Rules: hand-written, not ML

We say this openly, because it is part of an honest answer:

| Part | How it works | Why rules here | Section |
|---|---|---|---|
| **Reading a question in Ask** | Patterns for length, era, level, learning style, "like X", "not Y", plus phrase rewrites ("not too long" means short) | No training data of student questions exists; rules are testable and every decision is shown to the student | 9 |
| **Learning style tags** | Keywords in each book's subjects and description | No labelled data of "how a book teaches" exists | 9 |
| **Everyday-word list** (49 words) | "scary" also searches horror, "money" also searches finance | Used together with EmbeddingGemma: the test showed the two together beat either alone, and the list is the backup when Ollama is off | 3, 3b |
| **Home shelf, location** | Subject keyword scoring; Dewey-style call numbers | Library conventions, not something to learn | 2, 11 |

**What could become ML next:** the learning-style tags could be a small trained classifier (naive
Bayes or logistic regression on books labelled by hand), and the hybrid weights could be learned with
gradient descent instead of grid search. Both fit in plain Python.

---

## 1. The big picture

![How the AI Librarian is built](docs/architecture.svg)

- **Band 1, prepared once:** `tools/fetch_catalog.py` builds `data/books.json` from Open Library;
  `tools/embed_words.py` asks EmbeddingGemma (in Ollama) for a vector per catalog word and saves
  `data/word_vectors.json`.
- **Band 2, the brain:** `recsys.py` (class `Library`) builds the BM25F index, the centered word map
  (`WordSpace`) plus the 49-word list, TF-IDF book vectors with 40 nearest books each, borrowed-together
  scores from simulated loans, and a quality score per book. The slow parts are cached in
  `data/model.json`.
- **Band 3, every request:** the browser talks to `app.py` (Flask) through pages and a small JSON API;
  the reader's last 40 actions live in the session cookie and are passed to the brain as their taste.

**Two halves:**
- **Build time** (slow, done once): download books, clean them, compute the similarity between
  every pair of books, simulate loans, tune weights. Results are saved to disk.
- **Run time** (fast, every request): search, ask, recommend. Every answer takes 1 to about 60 ms
  (measured: search 1 ms, similar books 2 ms, Picked for you 12 ms, Ask about 60 ms since
  EmbeddingGemma was added; a question word never seen before costs about 0.5 s once, for the
  call to Ollama). Start-up takes 0.6 s, most of it reading the 9 MB word map.

**Why split it like this:** comparing every book with every other book is 511 x 511 = about 260,000
comparisons. Doing that for every visitor would be slow and wasteful, because the answer never
changes until the catalog changes. So it is computed once and cached. The cache is keyed by a hash
of the book list, so if the catalog changes, the model rebuilds itself automatically (1.5 s).
The word map is rebuilt by hand with `tools/embed_words.py` (about 1 minute), because it needs
Ollama running; the app itself never needs Ollama to start.

### Design choices for the web part

| Choice | Why | What we did not do, and why |
|---|---|---|
| **Flask** | Requested for the project; small, easy to read, one file. | Django: too much setup for a single-purpose app. |
| **Pages + a small JSON API** (`/api/search`, `/api/ask`, `/api/recommend`, `/api/similar`, `/api/event`) | Pages load instantly with the main content; the live parts (instant search, answers, recommendation rows) fetch JSON in the background, so the page never reloads while typing. | A single-page app framework (React): more code and a build step, nothing gained here. |
| **Books in a JSON file, not a database** | 511 books fit in memory (under 1 MB). Reading them once at start is simpler and faster than a query on every request. | SQLite or Postgres: worth it with thousands of books or many writers; overkill for a read-only catalog. |
| **The reader's history in the session cookie** | Recommendations need to know what *you* did, but a guest has no account. The signed cookie keeps the last 40 actions with no database and no personal data stored on the server. | A users table: needed for real accounts later, not for a demo where guests are welcome. |
| **Student vs guest** | Guests can search, ask and get recommendations (anyone can browse a library). Only students can reserve, because reserving needs to know who will collect the book. | Forcing sign-in: would block the main use (P1) behind a form. |

---

## 2. The data: real books from Open Library

**Problem:** a librarian is only as good as its shelves. Made-up books cannot be checked, and a
small hand-made list (our first version had 42) makes every recommendation look the same.

**What we use:** [Open Library](https://openlibrary.org/developers/api), the free catalog run by the
Internet Archive. `tools/fetch_catalog.py` asks its search API for 16 shelves, then downloads each
book's description.

**Why Open Library:**
- Real metadata: title, author, first-published year, subjects, page count, description.
- Real reader signals: average rating, number of ratings, how many people read it or want to.
- Covers served free, and an `ebook_access` field telling us if the Internet Archive has a copy
  anyone can read or borrow (powers the "Read online" button, P8).
- Free, no API key, so rule 5 holds.

**How the books are chosen and cleaned, and why each step exists:**

| Step | Why |
|---|---|
| 16 shelves with about 32 books each, chosen by how many people have the book on their reading log | A real library covers many subjects. Equal shelves stop one subject from taking over the recommendations. Most-read first means students will recognise many titles. |
| Non-fiction shelves exclude fiction in the query | So "Psychology" means the science, not novels with a psychologist in them. |
| Skip books with no cover, no author, or fewer than 3 ratings | No cover looks broken; fewer than 3 ratings makes the rating meaningless. |
| Skip titles not in Latin script | The interface is in English; a student cannot search for a title they cannot type. |
| Clean subjects: split "A -- B / C", drop noise tags ("Accessible book", "Protected DAISY"), drop vague tags ("Fiction"), drop tags in other languages, keep at most 16 | Subjects are the strongest signal for "what is this book about". Noise tags would make unrelated books look similar. |
| Clean descriptions: remove markdown and source notes, cut to 700 characters | Keeps the text about the book, not about the edition. |
| **Home shelf from the book's own subjects** (`home_shelf`) | Open Library's search matches loosely, so The Intelligent Investor first came back under "History". We now score each shelf by how many of the book's subjects match it, and move it only when the evidence is clear. 42 books moved to the right shelf. |
| Every download cached in `data/raw/` | The app and the rebuild work offline, and we never ask Open Library twice for the same thing (polite use, 0.4 s pause between calls). |

**What is not real (and labelled as demo in the app):** number of copies, reservations, the floor
plan, and the borrowing history of 260 simulated students. A school project has no real loan
records, and inventing "real-looking" ones without saying so would break rule 4.

---

## 3. Search: BM25F with typo tolerance

**Problem (P2):** "I know roughly what I want, but not the exact title or spelling."

### What we use
**BM25**, the ranking formula used inside real search engines (Lucene, Elasticsearch), in its
**field-weighted form (BM25F)**. Every book is turned into a bag of words from five fields:

| Field | Weight | Why this weight |
|---|---|---|
| Title | 3.0 | If your word is in the title, that is almost certainly the book you mean. |
| Subjects | 2.2 | Librarian-assigned topics are the most reliable description of content. |
| Author | 2.0 | People often search by author. |
| Shelf | 1.6 | "fantasy" should find the Fantasy shelf. |
| Description | 1.0 | Useful, but blurbs mention many things in passing. |

For each search word, a book's score is:

```
score = IDF(word) x  f x (k1 + 1) / ( f + k1 x (1 - b + b x bookLength / averageLength) )
        k1 = 1.3, b = 0.72
```

In plain words:
- **f (how often the word appears in the book)** raises the score, but with diminishing returns
  (k1): the 10th mention adds much less than the 1st. A blurb cannot win by repeating a word.
- **IDF (how rare the word is in the whole library)**: "dragons" is in a few books, so it counts a
  lot; "book" is everywhere, so it counts almost nothing.
- **Length normalisation (b)**: a long description has more words by chance, so it is scaled down.
  Without this, the longest blurbs would win every search.

### Extra steps around BM25

| Step | Example | Why |
|---|---|---|
| Stop words removed | "the", "a", "about" | They match everything and mean nothing. |
| Light stemming | "investing", "investment", "invests" all become "invest" | Students should not have to guess the exact word form. |
| Prefix matching (weight 0.7) | typing "philos" already finds philosophy | Results appear while you type (instant search). |
| One-typo tolerance (weight 0.6, words of 5+ letters) | "dystpia" finds dystopia | Spelling mistakes are the most common reason a search fails. Weighted lower so exact matches still win. |
| All words must match (search bar) | "harry potter" does not return every "Harry" | In the search bar you usually mean all your words. |
| Any word may match (Ask) | "AI without maths" | Questions in normal words contain words that are not in any book; requiring all of them returned nothing. |
| Final order adds 0.15 x quality | among equal matches, the better-loved book first | Ties are common for short queries. |

### Why BM25, and not something else

| Option | Why not (for this project) |
|---|---|
| SQL `LIKE '%word%'` | No ranking at all: a passing mention and the perfect book look the same. No typo handling. |
| Plain TF-IDF | Works, but has no saturation or length normalisation, so long descriptions win unfairly. BM25 fixes exactly that. |
| Sentence embeddings instead of BM25 | Turning the whole question and each whole book into one vector each. It cannot say *which words matched* (rule 2), and it was more than our librarian needs. We use embeddings **word by word** on top of BM25 instead (section 3b), so the matching words can always be shown. |

---

## 3b. Words that mean the same: EmbeddingGemma, word by word

**Problem (P2, P3):** a student types "spooky ghosts", but the books say *haunted* and *paranormal*.
BM25 only counts words that are written the same, so those books are missed. Before, we fixed this
with a hand-written list of 49 everyday words. Our mentor asked us to use an embedding model and
k-nearest neighbours instead, and to be able to explain exactly how things are compared.

### What we use

1. **Build time** (`tools/embed_words.py`, about 1 minute): every word in the catalog (all subject words,
   plus description words found in 2 or more books: 4,930 words) is sent to **EmbeddingGemma**, running
   locally in Ollama. For each word it returns 768 numbers that describe its meaning. We keep the
   first 256 (the model is trained so the shorter version still works; this is called *Matryoshka*
   learning) and save them in `data/word_vectors.json` (9 MB).
2. **Centering** (`WordSpace.__init__`): we subtract the average of all 4,930 vectors from each one,
   then scale each back to length 1 (see "the hubness problem" below for why).
3. **Run time** (`expand_topic`): for each word of the question, compare it with all 4,930 catalog words
   by **cosine similarity** and take the nearest. A word that is not in the catalog ("galaxies") is
   sent to Ollama once and remembered.
4. Keep at most **4 neighbours** per word, only if similarity is **at least 0.45**, and only **one
   word per root** (fear / feared / fearful all count as "fear").
5. The neighbours join the BM25 search with weight **0.8 x similarity**. The student's own words keep
   weight 1, so they always count most. The hand-written list is used as well.
6. The page shows the borrowed words in an **"Also searched"** chip, so a reader can see why a book
   matched (rule 2).

```
"spooky ghosts"
   spooky ─> vector ─> compare with 4,930 catalog words ─> haunted 0.71, paranormal 0.65, haunts 0.62,
                                                           horror 0.62, ghosts 0.61, occultism 0.56 ...
            keep 4 roots: haunted, paranormal, horror, occultism  (haunts = same root as haunted,
                                                                    ghosts = already in the question)
   ghosts ─> vector ─> ghost 0.76 (same root, skipped), paranormal, haunted ... (already kept)
   BM25 searches: spooky, ghosts, horror (weight 1; horror also comes from the word list)
                + haunted 0.57, paranormal 0.52, occultism 0.45 (weight = 0.8 x similarity)
```

### How we compare things (the question our mentor asked)

| What is compared | Unit | How | k |
|---|---|---|---|
| A question with a book | words | BM25F: count matching words per field, rare words count more | all books scored |
| A question word with other words | **one word with one word** | EmbeddingGemma vectors, cosine similarity | 4 nearest words |
| A book with another book | a book's weighted word list | TF-IDF vectors, cosine similarity | 40 nearest books |

We never compare whole sentences. This was a team decision: sentence embeddings felt like overkill,
and word by word keeps every step explainable.

### Things we learned while testing (and fixed)

| What went wrong | Why | Fix |
|---|---|---|
| Unrelated words scored about 0.65, so our first floor (0.6) let everything through | One word alone has no context, and all word vectors from the model share a common direction | **Centering**: subtract the average vector. Unrelated words now score about 0 |
| The same few words ("title", "guan", "jia") were "close" to almost every question word | The **hubness problem**: in high-dimensional spaces a few points sit near the centre and become everyone's neighbour (Radovanović et al. 2010) | Centering removes this too (Mu and Viswanath 2018) |
| Nonsense ("asdfgh") got neighbours, so the librarian no longer said "I could not match that" | Every word has *some* nearest word | After centering its best match is 0.33, below the 0.45 floor, so it is dropped |
| "scary" brought in fear, feared and fearful, so "fear" counted three times and self-help books about fear came in | Our stemmer turns all three into "fear" | One word per root |
| Words that are only *spelled* alike ("stars" -> "tar", "austen"; "robots" -> "robinson") | A word alone is partly embedded by its letters | Mostly removed by centering and the floor; some remain |

### Result (`tools/compare_expansion.py`, 20 test questions, shelves decided before running)

| Method | Precision@6 | Time per question |
|---|---|---|
| Only the student's words | 49% | 4 ms |
| + hand-written word list | 66% | 6 ms |
| + EmbeddingGemma only | 64% | 230 ms* |
| **+ both (what the app uses)** | **70%** | 61 ms |

\* Most of this is the first call to Ollama for words not in the catalog; after that they are cached.

EmbeddingGemma alone is about as good as the list we typed by hand, but it works for *any* word, not
just 49. Together they are the best: compared with the list alone, 8 questions got better ("the human
brain" 2 to 4 right), 9 stayed the same and 3 got worse ("a scary book for a rainy night" 3 to 1). The difference is small (70% vs 66% is 5 more right books out
of 120), and we chose the settings on these same 20 questions, so the true gain may be smaller.

### Why this design

| Choice | Why |
|---|---|
| Word by word, not sentences | Explainable: we can show the exact words that were added (rule 2). |
| Store vectors once, compare in Python | No Ollama call for the 4,930 known words; no numpy needed (rule 5). |
| Keep the hand-written list | Together they score best: embeddings improved 8 of 20 questions but made 3 worse, and the list holds those up. It is also the backup when Ollama is off. |
| App works without Ollama | Known words have stored vectors; new words fall back to the list. Nothing breaks. |
| 256 numbers, not 768 | 3 times faster comparisons, nearly the same quality (Matryoshka). |

---

## 4. "Close in theme": content similarity with TF-IDF and cosine

**Problem (P4, P1 "like 1984"):** to recommend, we must know which books are about similar things.

### What we use
Each book becomes a **TF-IDF vector**: a list of terms with weights. The terms describe what the
book is *about*, so we use different ingredients than search:

| Ingredient | Weight per mention | Why |
|---|---|---|
| Theme tags (`theme:horror`, `theme:money`...) from a 25-theme word list | 5 | Groups subjects worded differently ("horror tales", "ghost stories") into one idea. |
| Whole subject phrases (`s:time travel`) | 3 | "time travel" as a phrase is much stronger evidence than "time" and "travel" separately. |
| Shelf (`shelf:Science Fiction`) | 3 | Books on the same shelf share a genre. |
| Subject words | 2 | |
| Description words | 1 | |
| Title | 0 | Titles are often poetic ("Blink", "1984") and say little about content. |

Weights per term use `(1 + log count) x log(N / documents with the term)`: repeated terms grow
slowly, rare shared terms count most.

Two books' similarity is the **cosine** of their vectors: 1.0 means the same mix of topics, 0 means
nothing in common. It ignores how long the description is, only the *direction* (the mix of topics).

### A design decision we learned the hard way
Our first version said 1984 was most similar to random books, with similarities around 0.05.
The cause: words that appear in only **one** book (like a character's name) can never make two
books similar, but they made every vector long, which shrank every real match. We now **drop terms
found in only one book**, and added subject phrases, shelf and theme tags. After this, 1984's
nearest books are Fahrenheit 451, The Time Machine, The Giver, Brave New World and The Handmaid's
Tale.

### Why precompute 40 neighbours per book
Similarity between all pairs is computed once (about 260,000 comparisons, about 1 s), and the top
40 per book are saved. Book pages and "like X" questions then just read the list (2 ms).

---

## 5. "Students who borrowed this also borrowed": item-item collaborative filtering

**Problem (P4, P5):** content similarity only finds books *about the same thing*. Real readers
connect books in ways subjects do not show (a student reading about investing may also borrow books on psychology, because markets are about behaviour).

### What we use
**Item-item collaborative filtering**, the method Amazon published in 2003 for "customers who bought
this also bought". For every pair of books A and B:

```
together(A, B) = (number of students who borrowed both) / sqrt(borrowers of A x borrowers of B)
```

This is the cosine similarity on borrowing. The square root stops very popular books from being
"borrowed together" with everything just because everyone borrows them.

### Why item-item and not user-user
- There are far fewer books (511) than possible readers, and book-to-book links change slowly,
  so they can be computed once.
- It works for a guest with only one or two clicks: we only need the books *they* touched, not a
  long history to compare them with other users.
- It explains itself: "Often borrowed with Dune".

### The simulated loans, and why they are honest
A school demo has no loan records, so `_simulate_loans` creates 260 students (fixed random seed 42,
so results are repeatable). Each student:
1. likes 1 to 3 shelves,
2. borrows 7 to 15 books, where each pick is: 55% a book close to one of their last three loans
   (following taste), 30% a book from a favourite shelf (browsing), 15% a popular book anyone might
   pick (word of mouth),
3. leans towards better-rated books.

The result is 2,890 loans over the real books. **Limitation we state openly:** because simulated
students choose partly by content similarity, the content method has an advantage in our tests
(section 9). With real loan records, this part would learn patterns content cannot see.

---

## 6. Quality: a fair score from ratings and readers

**Problem (P3):** "Too many results. Which ones are good?"

A book rated 5.0 by 2 people should not beat a book rated 4.3 by 400. We use a **Bayesian average**
(the same idea IMDb uses for its top-250 list):

```
fair rating = (library average x 25 + book rating x number of ratings) / (25 + number of ratings)
```

A book with few ratings is pulled towards the library average; a book with many ratings keeps its
own. Then:

```
quality = 0.6 x (fair rating - 3) / 2   +   0.4 x log(readers + want-to-read) / log(max)
```

The log makes the step from 10 to 100 readers count as much as 100 to 1,000, so very famous books
do not crush everything. Quality is never the main signal (5 to 23% of a score), only a tie-breaker
and a safety net.

---

## 7. Your taste profile

**Problem (P4):** "What should *I* read next?"

Every action the reader takes is logged in their session: view, save, reserve, pick (during the
first-visit picker) and "not for me". The **taste profile** is a weighted sum of the content vectors
of those books:

| Action | Weight | Why |
|---|---|---|
| Opened the book page | 1 | Mild interest, maybe just curious. |
| Picked it on the welcome screen | 3 | You said you enjoyed it. |
| Saved it | 3 | Clear interest. |
| Reserved it | 4 | Strongest signal: you are actually going to read it. |
| Not for me | -2.5 | Pushes similar books down, not only that one. |

Each older action is multiplied by 0.93 (the 10th most recent action counts about half), so the
profile follows what you are into *now*. Only the last 40 actions are kept.

**Cold start (P7):** a new reader has no history, so recommendations would just be "popular books".
The home page instead shows 16 well-known books, one from each shelf, and asks for three you liked.
Those three are saved as "pick" actions, so the very first recommendations are already personal.

---

## 8. Putting it together: the hybrid score and diversity

### The hybrid score ("Picked for you")
```
score = 0.55 x taste  +  0.15 x borrowed together  +  0.05 x quality
```
- **taste:** cosine between your profile and the book's vector (section 4 + 7).
- **borrowed together:** how often the book was borrowed with the books you touched (section 5).
- **quality:** section 6.

Books you reserved or marked "not for me" are never recommended again.

**Why a hybrid:** each method fails somewhere. Content alone keeps showing books of the same kind
and cannot see reader patterns. Borrowed-together alone fails for new or rarely borrowed books.
Popularity alone gives everyone the same list. Mixing them covers each other's gaps.

**Why these weights:** they were not guessed. They were chosen automatically on held-out data
(section 9), from a grid of 18 combinations.

### Diversity: Maximal Marginal Relevance (MMR)
**Problem (P5):** the six best matches for a Harry Potter reader are six Harry Potter books.

MMR (Carbonell and Goldstein, 1998) picks the list one book at a time:

```
next pick = the book with the highest   lambda x score  -  (1 - lambda) x (similarity to books already picked)
```

The first pick is simply the best. Each next pick must be good *and* different from what is already
on the list. lambda is also tuned on data (0.95 for recommendations, 0.75 for Ask, 0.8 for "close in
theme"), trading a tiny bit of accuracy for lists that are more varied.

The home page also has a **Something different** row: one top book from each shelf you have not
touched yet, so the system does not trap you in one corner of the library.

---

## 9. Ask the librarian: understanding a question in normal words

**Problem (P1, P10, P12):** "I don't know what I want; I can only describe it."

Example: *"something like 1984 but not too long"*. The pipeline:

| Step | What happens | Why |
|---|---|---|
| 1. Rewrite tricky phrases | "not too long" -> short, "not technical" / "without maths" -> beginner, "I like / I love" removed, "real people" -> biography | Negations flip meaning. A word-based system would read "not too long" as *long*. We found these by testing (WORKSHEET section 4). |
| 2. Read the intent with patterns | length (short / long), era (classic / recent), level (beginner), **learning style** (by doing / with pictures / through stories / big ideas), "like <book>", "not <thing>" | These are the things students actually ask for. Each is shown back as a chip ("Length: short"), so a wrong guess is visible at once. |
| 3. Find "like X" | X is searched with BM25; its 40 nearest books join the candidates | Lets students describe taste with a book instead of words. |
| 4. Topic words | Remaining words, minus filler ("want", "learn", "book"), expanded with the everyday-word list ("money" -> finance, investing, wealth) | Students say "scary", subjects say "horror". |
| 5. Retrieve | BM25, any word may match | |
| 6. On-topic gate | A book must match by subjects or theme, or score very high on text. Weak matches (under 0.22 of the best) are dropped | Stops books that mention a word once in their blurb ("money" in a romance novel). |
| 7. Fit | Multiplies the score: too long when you said short x0.45, too modern when you said classic x0.55, over 450 pages when you said beginner x0.5, other learning style x0.7, anything you said "not" to removed | Soft penalties, not hard filters: if nothing fits perfectly, you still get the closest books instead of nothing. |
| 8. Score | `fit x (0.62 x match + 0.23 x quality + 0.15 x your taste)` | Match leads; quality and taste break ties. |
| 9. Diversify | MMR, lambda 0.75 | |
| 10. Explain | Reasons from the book's data, location, a sentence saying what was understood | Rule 2. |

**Questions about your own taste** ("recommend me something based on what I like", "what should I
read next", "a short book I would like", "more like the ones I saved"). Before 2026-12-19 these were
read as topics: "based on what I like" searched for the word *based*, and "the ones I saved" was
matched to a book called *Save Me an Orange*. Now:

| Case | What happens | Why |
|---|---|---|
| A "use my taste" phrase is found (`MINE` pattern: based on what I like, for me, I would like, read next, recommend me, like the ones I saved, my taste...) | The phrase is removed and `intent["mine"]` is set; the page shows a "Using: your saved and opened books" chip | It is a request to use the reader's history, not words to search for |
| Nothing else is asked, reader has history | The **Picked for you** engine runs (taste + borrowed together + quality + MMR), with the fit rules of step 7 multiplied in, and books already opened or saved left out. The answer says how many picks really fit the wishes ("5 of them are short; the rest are very close to your taste") | One recommender, one set of weights, tested in section 12. Wishes stay a nudge, so the answer says honestly when not all picks fit |
| Nothing else is asked, no history | Says "I do not know your taste yet", asks the reader to open or save a few books or name one, and shows well-loved books meanwhile | A new guest has no taste to use; pretending would be guessing |
| A topic is asked as well ("space books I would like") | Normal Ask, but taste counts 35% instead of 15% (`0.50 match + 0.15 quality + 0.35 taste`), and known books are left out | The topic still decides *what*; taste decides *which* |

**Unclear questions (P12):** if nothing passes (e.g. "good book", "asdfgh"), it says so plainly,
shows one well-loved book per shelf (or books near your taste if you have used the app), and tells
you what to add: a subject, mood, length or a book you liked. If you ask for a learning style that
no book on the topic has, it says so instead of pretending.

**Why rules and not a language model:** a language model would understand more phrasings, but it can
invent books (rule 1), needs a paid API or a large download (rule 5), and is slower (rule 3). Our
parser is about 40 lines, fully testable, and every decision is shown to the student. The trade-off:
unusual phrasings can be missed, which is why we keep a test table and add rules when a test fails.

### Learning style (teacher's focus point)
Each book gets one style from its own data (`style_of`):
- **With pictures:** subjects mention illustrations, comics, graphic novels, diagrams, atlases.
- **By doing:** non-fiction whose subjects or blurb mention exercises, problems, handbook, how-to,
  step by step, projects, programming.
- **Through stories:** fiction, biography, history, memoir.
- **Through big ideas:** the rest (theory, philosophy, popular science).

Result: 212 story, 173 big ideas, 106 by doing, 20 with pictures.

**Why only a nudge (x0.7) and never a filter:** research has found little evidence that matching
teaching to a "learning style" improves learning (Pashler et al., 2008, *Psychological Science in the
Public Interest*). So we treat it as a **preference** the student states, like "short", not as a
diagnosis. A great book in another style can still appear.

---

## 10. Why every pick explains itself

**Problem (P6):** "Why should I trust this?"

`_explain` writes at most three short reasons, strongest first, each read straight from data:
- "Shares dystopias and censorship with 1984" (subjects the two books share)
- "Close in theme to 1984" (content similarity, when no subject is shared)
- "Often borrowed with Dune" (borrowed-together score above 0.15)
- "Rated 4.2 by 152 readers" (only when there are 10+ ratings and the rating is 4+)
- "Teaches by doing", "190 pages", "First published 1953" (when you asked for that)

Under each pick, **How I scored it** shows the actual numbers (match, taste, borrowed together,
quality) as bars. Nothing is generated text, so nothing can be made up.

---

## 11. Availability and exact location

**Problem (P8, P11):** "Is it in, and where do I walk?"

- **Copies:** 1 to 3 per book, some out on loan, fixed per book (computed from a hash of the book's
  id, so the number does not change between visits). Students can reserve; when none are free, they
  join a waiting list. Demo data, labelled.
- **Read online:** if the Internet Archive has a public or borrowable copy, the book page links to it
  (real data: 91 public, 196 borrowable).
- **Location** (`locate` in app.py):
  - **Call number** in the Dewey style that real libraries use: the class number of the shelf
    (e.g. 650 business, 006.3 artificial intelligence, 823 English fiction) plus the first three
    letters of the first author's surname: "650 GRA" for Graham.
  - **Floor and aisle:** a fixed demo floor plan, fiction on the ground floor, people and ideas on
    the first floor, money, maths, science and computing on the second.
  - **Bay 1 to 8:** by the author's surname, A to Z, exactly how real shelves are ordered, so the bay
    map on the book page shows where along the aisle to walk.
  - **Shelf row 1 to 5:** fixed per book (demo).

**Why Dewey style:** it is what students will meet in any real library, so the skill transfers.

---

## 12. How we know it works: evaluation

**Problem:** "advanced" means nothing unless it is measured.

### Method: hide the last book, see who finds it
For each simulated student (leave-last-out evaluation, standard for recommenders):
1. **Validation:** hide their second-to-last loan, recommend 10 books from the rest. Try all 18
   weight combinations and keep the one that ranks the hidden book highest (NDCG). Then choose MMR's
   lambda the same way, with a small bonus for variety.
2. **Test:** hide their **last** loan, which tuning never saw, and measure every method.

Using separate validation and test books stops us from tuning the weights to fit the test, which
would make the results look better than they are.

### Metrics
- **Hit rate @10:** share of students whose hidden book appears in the top 10.
- **NDCG @10:** like hit rate, but more credit for ranking it higher.
- **Coverage:** share of the whole catalog that appears in anyone's list (low = the same few books
  for everyone).
- **Diversity:** how different the books in one list are from each other.

### Results (test split, 260 simulated students)

| Method | Hit rate @10 | NDCG @10 | Coverage | Diversity |
|---|---|---|---|---|
| Most popular | 5.4% | 0.024 | 2.5% | 0.94 |
| Borrowed together only | 11.5% | 0.058 | 94.3% | 0.92 |
| Content only | 25.0% | 0.122 | 79.3% | 0.85 |
| **Hybrid (ours)** | 21.5% | 0.108 | 80.8% | 0.87 |

**Honest reading:**
- Every personal method beats "most popular" by 2 to 5 times, so personalisation clearly works.
- Popular gets only 2.5% coverage: everyone sees the same 13 books. That is the problem P5 describes.
- Content-only wins on hit rate here **because the simulated students were generated partly by
  content similarity** (section 5). The test favours it by design.
- We keep the hybrid because it also learns from borrowing patterns, covers more of the catalog,
  gives more varied lists, and would gain the most from real loan data. With real loans, this table
  is the first thing to re-run.

These numbers are recomputed on startup and shown live on the **How it works** page.

---

## 13. Limitations and next steps

| Limitation | Next step |
|---|---|
| Borrowing history is simulated. | Plug in real anonymised loan records; the code already accepts them. |
| Ask uses hand-written rules, so unusual phrasings can be missed. | Keep growing the test table. |
| Word by word cannot read phrases: "keeps me up at night" is separate words; "rainy night" pulls in books that mention "night". | Embed short phrases (two words) as well, and test. |
| EmbeddingGemma's settings were chosen on the same 20 questions they are scored on. | Write 20 new questions and test once without changing anything. |
| Some neighbours are other languages (geld, amour) or spelling look-alikes. | Keep only English words, or words that appear in English subjects. |
| 511 books in memory. | Fine up to tens of thousands; beyond that, move the index to SQLite full-text search. |
| Floor plan and copies are demo values. | Connect to the library's real catalog system. |
| Learning style comes from subjects and blurbs, so it is approximate (only 20 picture-led books found). | Add a field librarians can set by hand. |

---

## Sources
- Robertson and Zaragoza (2009), *The Probabilistic Relevance Framework: BM25 and Beyond* (BM25, BM25F).
- Linden, Smith and York (2003), *Amazon.com Recommendations: Item-to-Item Collaborative Filtering*.
- Carbonell and Goldstein (1998), *The Use of MMR, Diversity-Based Reranking for Reordering Documents*.
- Pashler, McDaniel, Rohrer and Bjork (2008), *Learning Styles: Concepts and Evidence*.
- Järvelin and Kekäläinen (2002), *Cumulated Gain-Based Evaluation of IR Techniques* (NDCG).
- Open Library API documentation: https://openlibrary.org/developers/api
- Vera et al. (2025), *EmbeddingGemma: Powerful and Lightweight Text Representations* (Google DeepMind).
- Kusupati et al. (2022), *Matryoshka Representation Learning* (shorter vectors that still work).
- Radovanović, Nanopoulos and Ivanović (2010), *Hubs in Space: Popular Nearest Neighbors in High-Dimensional Data*.
- Mu and Viswanath (2018), *All-but-the-Top: Simple and Effective Postprocessing for Word Representations* (centering).
