# The AI Librarian, explained simply

This is the short, plain-words version. It says **what we built, why, and how each part works**,
so anyone on the team can explain it out loud. The full technical version is [BACKEND.md](BACKEND.md),
and the teacher's questions are answered in [WORKSHEET.md](WORKSHEET.md). Practice answers for back-end questions: [TEACHER-QA.md](TEACHER-QA.md).

---

## 1. The problem

A student walks into a library and thinks "I want something scary" or "something like 1984 but
shorter". A normal catalog search only works if you already know the title or the exact word the
book uses. So the student gives up, or asks a librarian who is busy.

**Our goal:** a website that acts like a good librarian. It understands normal questions, picks real
books, says *why* it picked each one, matches how you like to learn, and tells you exactly which shelf
to walk to.

---

## 2. The books

- We downloaded **511 real books** from Open Library (the Internet Archive's free book database):
  titles, authors, subjects, descriptions, page counts, ratings.
- Each book gets one **home shelf** (Fantasy, Business, Programming...) chosen from its own subjects.
- Each book gets a **call number and location** (floor, aisle, bay, shelf), like a real library. The
  floor plan is demo data and is labelled as demo.

**Why real books:** our first version had 42 books we typed ourselves. Every recommendation looked the
same. Real data makes the tests honest.

---

## 3. The architecture: how the parts connect

### The whole system on one page

![How the AI Librarian is built](docs/architecture.svg)

**How to read it, top to bottom:**

1. **Prepared once (orange).** We download real books from Open Library, clean them, and save 511
   books. Then EmbeddingGemma turns 4,930 words from those books into numbers: the *word map*.
2. **The brain (green).** One Python file, `recsys.py`, reads the books and the word map. It has six
   parts: search, similar words, similar books, borrowed together, book quality and your taste.
3. **Every time you use the site (blue).** You type or click in the browser. The web server
   (`app.py`) passes your question and your history to the brain, and the brain sends back ranked
   books with reasons and their shelf location.

(Also saved as a picture, [docs/architecture.png](docs/architecture.png), for slides or a report.)

### Two halves, and why

Think of a restaurant: the **kitchen prep** happens before opening (chopping, sauces), and **cooking
an order** happens fast when a customer asks.

| Half | What happens | How long | Why split |
|---|---|---|---|
| **Build time** (prep) | Download books, turn 4,930 words into vectors, compare every book with every other book (511 x 511, about 260,000 pairs), simulate loans, tune the weights | about 1 to 2 minutes, once | These answers never change until the books change, so doing them for every visitor would be wasted work |
| **Run time** (cooking) | Search, Ask, recommend, similar books | 1 to 60 ms per answer | Uses the saved results, so it feels instant |

The saved results are labelled with a fingerprint of the book list. If the books change, everything
rebuilds by itself.

### What happens when you press "Ask"

Example question: **"a short spooky book for a beginner"**

1. **Read the question.** Rules find the wishes: "short" means 300 pages or fewer, "for a beginner"
   means easy. What is left is the topic: *spooky*.
2. **Widen the topic.** EmbeddingGemma's word map adds the nearest words (haunted, paranormal);
   the hand-typed list adds horror.
3. **Find candidate books.** BM25 scores every book by those words.
4. **Push down weak matches.** A match in a book's subjects or shelf counts fully. A book that only
   mentions the word once in its description counts much less, or is dropped.
5. **Check the wishes.** Each book's score is multiplied down if it does not fit: too long, too hard,
   wrong learning style.
6. **Score.** 62% how well it matches + 23% how good the book is + 15% how well it fits your taste.
7. **Add variety** (MMR), so the 6 picks are not all from one series.
8. **Explain** each pick and add where to find it on the shelf.

Real answer: Coraline (176 pages), A Christmas Carol (114), The Picture of Dorian Gray (246), Carrie
(255), Frankenstein (240), Dr Jekyll and Mr Hyde (130). All short, all spooky.

### What happens when you ask about *yourself*

Example: **"what should I read next"** or **"recommend me something based on what I like"**.

These words are not a topic: they mean "use what you know about me". So the librarian spots phrases
like *based on what I like*, *for me*, *I would like*, *read next*, *recommend me*, *like the ones I
saved*, and does this instead:

| Your situation | What it does |
|---|---|
| You have opened or saved some books | Uses the **Picked for you** engine (your taste + "borrowed together" + quality + variety). It leaves out books you already know, and still listens to "short", "classic", "for a beginner". Shows a chip: "Using: your saved and opened books" |
| You are new and have done nothing yet | Says honestly: "I do not know your taste yet", asks you to save a few books or name one you enjoyed, and shows well-loved books meanwhile |
| You also gave a topic ("space books I would like") | Searches the topic as normal, but your taste counts more (35% instead of 15%) |

Real answer, after saving The Hobbit and Eragon: The Fellowship of the Ring, Six of Crows, The Lion
the Witch and the Wardrobe, Fire & Blood, Harry Potter and the Prisoner of Azkaban, Alice in
Wonderland, each with a reason like "Shares elves and dwarves with The Hobbit".

**Before we fixed this**, "what should I read next" searched for the word *next* and suggested
*The Millionaire Next Door*. A good example of why we test with real questions.

### What we decided about the architecture, and why

| Decision | Why | What we did not do |
|---|---|---|
| **All the "brain" in one Python file** (`recsys.py`), written by hand | Every formula can be read and explained line by line; nothing extra to install | Libraries like scikit-learn or numpy (more to install, and harder to explain what happens inside) |
| **Books in a JSON file, not a database** | 511 books fit easily in memory, and nobody edits them while the app runs | A database: worth it for thousands of books or many editors |
| **Heavy work saved to disk** (`model.json`, `word_vectors.json`) | Starting the app takes 0.6 s instead of minutes | Recomputing everything on every start |
| **EmbeddingGemma runs outside the app** (in Ollama), and is optional | The app never depends on it: words already saved still work, new words fall back to the hand-typed list | Calling an online AI service (costs money, needs internet, slow) |
| **Your history in a cookie, not an account** | Guests get personal recommendations without signing up, and nothing personal is stored on the server | A users table (needed later for real accounts) |
| **Pages + small JSON answers** | Search updates while you type without reloading the page | A big front-end framework like React (more code, nothing gained here) |

### What changed in the architecture this time

| Before | After |
|---|---|
| Similar words came only from a 49-word list we typed | A word map of 4,930 words from EmbeddingGemma, **plus** the list |
| Nothing was prepared for word meanings | A new build step (`tools/embed_words.py`) and a new saved file (`data/word_vectors.json`, 9 MB) |
| The page did not show why extra words matched | An "Also searched" label on the results page |
| Ask took about 2 ms | Ask takes about 60 ms (comparing each question word with 4,930 words in plain Python) |

---

## 4. Searching: how a question finds books

**Think of it like this:** every book is a bag of words (its title, author, subjects, description).
When you search, the librarian counts how many of your words are in each bag.

But it does not count all words equally (this is the **BM25** method):

| Rule | Why |
|---|---|
| A word in the **title** counts 3 times more than a word in the description | If "dragon" is in the title, the book is probably *about* dragons |
| **Rare words count more** than common words | "dystopia" says much more than "book" |
| Saying a word 50 times does not make a book 50 times better | Stops long blurbs from winning just by being long |
| "investing", "invest", "investment" all match | You should not have to guess the exact word form |
| One typo is forgiven ("dystpia" finds dystopia) | Spelling mistakes are the most common reason a search fails |

---

## 5. The new part: EmbeddingGemma, word by word

### The problem it solves

A student types **"spooky ghosts"**. The right books say *haunted* and *paranormal*. Those are
different words, so the counting in section 3 misses them.

Before, we fixed this with a **list we typed by hand**: "scary" also means horror, "money" also means
finance. But we only typed 49 words. Any word we forgot did not work.

Our mentor told us to use **EmbeddingGemma** (a small AI model from Google that turns words into
numbers) and **k-nearest neighbours**, and to be able to explain how things are compared.

### How it works, step by step

**Step 1: turn every word into a point on a map.**
EmbeddingGemma reads a word and gives back a list of numbers. You can think of those numbers as a
*position on a huge map of meanings*. Words with similar meanings land close together: "spooky" lands
near "haunted"; "money" lands near "finances".

We did this once for all **4,930 words** that appear in our books, and saved the result in a file.
It took about 1 minute.

**Step 2: when a student asks a question, look around each word on the map.**
For each word in the question, we measure how close it is to every one of the 4,930 words. "How
close" is measured with **cosine similarity**: 1 means the same direction (same meaning), 0 means
unrelated.

**Step 3: borrow the nearest few words (k-nearest neighbours).**
We take the **4 closest words** (that is the "k" in k-nearest neighbours, k = 4), but only if they
are really close (score at least 0.45).

**Step 4: search with the borrowed words too, but trust them less.**
The student's own words count fully. Borrowed words count less (0.8 x how close they are). So
"spooky" still matters most, but "haunted" can now find books too.

**Step 5: show what we borrowed.**
On the results page there is an **"Also searched: haunted, paranormal, occultism"** label. Anyone can
see exactly why a book showed up.

```
"spooky ghosts"
     │
     ├─ spooky ──> map ──> nearest: haunted 0.71, paranormal 0.65, horror 0.62, occultism 0.56
     └─ ghosts ──> map ──> nearest: ghost (same word, skipped), the rest already taken
     │
     v
search for: spooky, ghosts  (full weight)  +  haunted, paranormal, occultism  (less weight)
```

### Why word by word, and not whole sentences?

We could have turned the *whole question* and *each whole book* into one point each. We chose not to:

- It is harder to explain. With one point per sentence, you cannot say *which words* matched.
- It felt like overkill for a library of 511 books.
- Word by word, every step can be shown: "you said spooky, we also searched haunted".

The full list of everything the librarian compares is in the next section.

---

## 6. Everything we compare, and with which algorithm

This is the answer to our mentor's question, "how do you compare things and books?"

### The one idea behind almost all of it

Turn each thing into a **list of numbers** (a vector). Think of the list as an **arrow**. Two things are
similar when their arrows **point the same way**. The measure for this is **cosine similarity**:

- 1 = pointing exactly the same way (same meaning, same topics)
- 0 = at right angles (nothing in common)

Then keep the **k closest** ones. That is **k-nearest neighbours (kNN)**.

What changes from row to row below is only *what* we turn into arrows, and *how*.

### The six comparisons

| # | What is compared | What each thing becomes | How closeness is measured | Algorithm | Where you see it |
|---|---|---|---|---|---|
| 1 | A **question** with a **book** | The question = its words. The book = its words in 5 fields (title, author, subjects, shelf, description) | Count matching words; title words count 3x, rare words count more, very long blurbs count less | **BM25F** (not cosine: a scoring formula) | Search bar, Ask |
| 2 | A **word** with other **words** | Each word = 256 numbers from **EmbeddingGemma** | Cosine similarity; keep the 4 closest above 0.45 | **Word embeddings + kNN (k = 4)** | "Also searched" in Ask |
| 3 | A **book** with another **book** (by topic) | Each book = its important words with weights: rare, telling words weigh more ("dystopia"), common ones less ("life") | Cosine similarity; keep the 40 closest for every book | **TF-IDF + cosine + kNN (k = 40)** | "Close in theme", "like 1984" |
| 4 | A **book** with another **book** (by borrowing) | Each book = the set of students who borrowed it | How often two books are borrowed by the same students, divided by how popular each is (so a bestseller is not "close" to everything) | **Item-item collaborative filtering** (cosine over loans) | "Students who borrowed this also borrowed" |
| 5 | **You** with a **book** | You = the books you opened, saved and reserved, added together (reserve counts 4x, a view 1x, "not for me" counts minus; older actions fade) | Cosine similarity between your arrow and each book's TF-IDF arrow | **Taste profile (Rocchio method)** | "Picked for you", the taste part of Ask |
| 6 | A **pick** with the **picks already chosen** | Book TF-IDF arrows, as in row 3 | Each next pick must be good **and** not too close to the ones already chosen | **MMR** (Maximal Marginal Relevance) | Every list, so you do not get 6 books from one series |

### How rows 2 and 3 differ (a common question)

- **Row 2 (EmbeddingGemma)** compares **single words** by **meaning**. It knows "spooky" and "haunted"
  are close even though they share no letters, because the model learned that from a huge amount of
  text.
- **Row 3 (TF-IDF)** compares **whole books** by the **words they share**. It knows *1984* and
  *Fahrenheit 451* are close because they share rare, telling words, like "Censorship" in their
  subjects.
- We use EmbeddingGemma only for words, never for whole books or whole questions. That was a team
  choice: whole sentences felt like overkill, and word by word lets us show exactly what matched.

### How the comparisons are combined

| Feature | Mix |
|---|---|
| **Ask the librarian** | 62% match to your question (rows 1 + 2) + 23% book quality + 15% your taste (row 5), then fit checks (length, level, style), then variety (row 6) |
| **Ask about yourself** ("what should I read next") | The Picked for you mix below, times the fit checks; books you already know left out. With a topic too: 50% match + 15% quality + 35% your taste |
| **Picked for you** | 55% your taste (row 5) + 15% borrowed together (row 4) + 5% quality, then variety (row 6). These weights were **learned**: we tried 18 combinations on held-back data and kept the best |
| **Similar books** | Close in theme (row 3) and borrowed together (row 4) |

---

## 7. What went wrong when we turned it on, and how we fixed it

This is the most useful part to tell the teacher, because it shows we tested it instead of trusting
the AI model blindly.

| What went wrong | Simple explanation | Fix |
|---|---|---|
| **Every word looked close to every other word** (unrelated words scored 0.65 out of 1) | Imagine every point on the map is crowded into one corner. Then everything looks "near" | **Centering:** we moved the whole map so the crowd sits in the middle. Now unrelated words score about 0 |
| **A few words were neighbours of everything** ("title", "guan" showed up for "AI", "python", "scary") | Some points sit right in the middle of the crowd, so they are close to everyone. This is a known problem called **hubness** | Centering fixed this too |
| **Nonsense got answers** ("asdfgh" matched "asked") | Every word has *some* nearest word, even a fake one | After centering, its best match is too weak (0.33 < 0.45), so it is ignored, and the librarian says "I could not match that" again |
| **The same idea counted 3 times** ("scary" brought fear, feared, fearful) | Our search already treats those as one word, "fear", so it was counted three times and pulled in self-help books about fear | Keep only one word per root |

---

## 8. Did it actually help? (the test)

We wrote **20 questions in everyday words** ("funny books", "galaxies and stars", "learn coding") and,
*before running anything*, wrote down which shelves a good answer should come from. Then we checked
what share of the 6 picks landed on a right shelf.

| Method | Right picks |
|---|---|
| Only the student's own words | 49% |
| + our hand-typed word list | 66% |
| + EmbeddingGemma only | 64% |
| **+ both together (what the app uses)** | **70%** |

**In plain words:**
- EmbeddingGemma alone is about as good as our hand-typed list, but it works for *any* word, not just
  the 49 we typed.
- Using both is the best. Compared with the list alone, 8 questions got better, 9 stayed the same,
  3 got worse.
- The gain is **small** (about 5 more right books out of 120), and we picked the settings using these
  same questions, so the real gain may be smaller. We say this openly.

---

## 9. What is still weak

- **It cannot read phrases.** "a scary book for a rainy night" got worse: "night" matched a TV show
  called "Nightline" in one book's blurb. Word by word sees "rainy" and "night" separately.
- **Some borrowed words are in other languages** ("money" also brings *geld*, which is German), or
  only *look* alike ("stars" brings "austen"). They rarely change the result, but they look odd.
- **It is slower:** about 60 ms per question instead of 2 ms. Still instant for a person.
- **It needs Ollama** (the program that runs EmbeddingGemma) for brand-new words. If Ollama is off,
  the app still works: it uses the saved map for known words and the hand-typed list for the rest.

---

## 10. The rest of the librarian, in one line each

| Part | What it does | Why |
|---|---|---|
| **Ask the librarian** | Reads "short", "classic", "for a beginner", "like 1984", "not romance" out of a normal question | Students do not speak in keywords |
| **Picked for you** | Learns what you like from what you open, save and reserve, and recommends more | A good librarian remembers you |
| **Students who borrowed this also borrowed** | Finds books that are often borrowed together | The same idea shops use ("customers also bought") |
| **Close in theme** | Finds books about similar things | For "I liked this, what next?" |
| **Variety** | Stops the list from being 6 books from the same series | Six Harry Potters is not a recommendation |
| **Learning style** | Tags books as by doing, with pictures, through stories, or through big ideas, and nudges matches up | The teacher asked for it. It only nudges, because research says learning styles are weak evidence |
| **Where to find it** | Call number, floor, aisle, bay, shelf, and a small bay map | So the student can walk straight to the book |
| **Every pick explains itself** | "About horror stories, rated 4.0 by 212 readers, Ground floor aisle C" | Students trust picks they can check |
| **Unclear questions** | "good book" or "asdfgh" get popular picks and a hint to say more | Never leave the student with an empty page |

---

## 11. How to run it

```bash
./run
```

To rebuild the word map after changing the books (needs Ollama with EmbeddingGemma):

```bash
ollama pull embeddinggemma
.venv/bin/python tools/embed_words.py
.venv/bin/python tools/compare_expansion.py
```

The last command reruns the 20-question test and prints the table in section 6.
