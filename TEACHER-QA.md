# Back end: answers for the teacher's questions

How to use this: each question has **Say this** (short, out loud) and **If he asks more** (the
detail). Learn the short answers; read the detail once so you understand it. Every number here
comes from our own runs. Full detail: [BACKEND.md](BACKEND.md). Plain overview: [EXPLAINED.md](EXPLAINED.md).

---

## The 30-second version (if he says "explain your back end")

> "Our librarian has three steps. First, **search**: it finds books whose words match the question,
> with title words and rare words counting more. Second, **meaning**: EmbeddingGemma turns words into
> numbers, so 'spooky' also finds 'haunted'. Third, **ranking**: it mixes how well a book matches, how
> good the book is, and the student's taste, then makes sure the list is varied. Every pick shows why
> it was chosen and which shelf it is on. All 511 books are real, from Open Library."

---

## 1. The big picture

**Q: How is the system built?**
- **Say this:** Two halves. A *preparation* half runs once when the books change: it downloads the
  books, builds the word map and compares every book with every other book. A *live* half answers each
  question in under a tenth of a second, using what was prepared.
- **If he asks more:** Like a restaurant: chopping and sauces are done before opening, cooking an
  order is fast. Comparing 511 books with each other is about 260,000 comparisons, so we do it once
  and save it (`data/model.json`). The code is one Python file, `recsys.py`, plus the Flask web
  server `app.py`. Picture: `docs/architecture.png`.

**Q: Why no database?**
- **Say this:** 511 books fit easily in memory, and nobody edits them while the app runs, so a file is
  simpler and faster.
- **If he asks more:** With thousands of books or many people editing, we would move to SQLite.

**Q: Why did you write the algorithms yourselves instead of using libraries?**
- **Say this:** So we can explain every line, and so the app installs anywhere with only Flask.
- **If he asks more:** No numpy or scikit-learn. The only outside model is EmbeddingGemma, and the
  app still works if it is switched off.

---

## 2. Search

**Q: What search algorithm do you use?**
- **Say this:** **BM25F**. It counts the question's words in each book, but rare words count more,
  title words count more, and repeating a word many times does not keep adding points.
- **If he asks more:**
  - Field weights: title 3, subjects 2.2, author 2, shelf 1.6, description 1.
  - Two settings: **k1 = 1.3** (how fast repeats stop counting) and **b = 0.72** (long descriptions
    are scaled down so they don't win just by being long).
  - "Rare words count more" is **IDF**: "dystopia" appears in few books, so it says a lot; "book"
    appears everywhere, so it says almost nothing.

**Q: Why BM25 and not something simpler?**
- **Say this:** Simple word matching has no ranking: a book that mentions "money" once looks the same
  as a book about money. BM25 is the standard ranking that fixes that.
- **If he asks more:** Plain TF-IDF has no limit on repeats and no length correction; BM25 adds both.

**Q: What if the student makes a typo?**
- **Say this:** One wrong letter is forgiven, so "dystpia" still finds dystopia. Half-typed words work
  too, so results show while typing.
- **If he asks more:** Typo matches count 0.6, half-word matches 0.7, exact matches 1, so the exact
  word always wins.

---

## 3. EmbeddingGemma (the mentor's part)

**Q: What is EmbeddingGemma and what do you use it for?**
- **Say this:** A small AI model from Google that turns a word into a list of numbers. Words with
  similar meanings get similar numbers. We use it so "spooky" also searches "haunted" and
  "paranormal", which BM25 alone would miss.
- **If he asks more:** Each word becomes 768 numbers; we keep the first 256, which still works because
  the model is trained that way (called Matryoshka), and it is 3 times faster.

**Q: Do you compare words or sentences?**
- **Say this:** **Words only, one word with one word.** Our team decided sentences were overkill, and
  word by word lets us show exactly which extra words were searched.
- **If he asks more:** The page shows "Also searched: haunted, paranormal", so you can always see why
  a book came up.

**Q: How exactly do you compare two words?**
- **Say this:** **Cosine similarity.** Think of each word's numbers as an arrow. If two arrows point
  the same way the score is near 1 (same meaning); at right angles it is 0 (unrelated).
- **If he asks more:** We compare the question word with all **4,930** words in our books and keep
  the **4 nearest** (k-nearest neighbours, k = 4), only if the score is at least **0.45**. They join
  the search with less weight (0.8 x the score); the student's own words count fully.

**Q: What went wrong when you first used it?**
- **Say this:** Every word looked similar to every other word: unrelated words scored about 0.65.
  We fixed it by subtracting the average word from all words, called **centering**.
- **If he asks more:**
  - It also fixed **hubness**: a few words like "title" came up as neighbours of everything.
  - Nonsense like "asdfgh" got matches; after centering its best score is 0.33, below 0.45, so it is
    ignored.
  - "fear", "feared", "fearful" counted three times; now we keep one word per root.

**Q: Did it actually help?**
- **Say this:** A little. On 20 test questions, right picks went from 66% with our hand-written word
  list to **70%** using both together. EmbeddingGemma alone got 64%.
- **If he asks more:** No expansion at all was 49%. 8 questions got better, 9 stayed the same, 3 got
  worse. We chose the settings on these same 20 questions, so the real gain may be smaller; we say so.

---

## 4. Recommendations

**Q: How does "similar books" work?**
- **Say this:** Each book becomes a list of its important words with weights, using **TF-IDF**. Two
  books are similar if they share rare, telling words. We save the 40 closest books for every book.
- **If he asks more:** TF-IDF = a word counts more if it is frequent in this book but rare in the
  others. Comparison is cosine similarity again. Words that appear in only one book (like a
  character's name) are dropped, because they made every similarity tiny.

**Q: How does "students who borrowed this also borrowed" work?**
- **Say this:** **Item-item collaborative filtering.** If many students borrow book A and book B,
  they are linked. We divide by how popular each book is, so a bestseller isn't linked to everything.
- **If he asks more:** Formula: shared borrowers / square root of (borrowers of A x borrowers of B).
  Same idea as Amazon's "customers also bought" (Linden et al. 2003).

**Q: Where does the borrowing data come from?**
- **Say this:** It is **simulated**, and labelled as demo: 260 pretend students with 2,890 loans,
  because a school project has no real library records.
- **If he asks more:** Each pretend student has favourite shelves and mostly borrows books close to
  what they read before. Fixed random seed 42, so it is the same every time. The code accepts real
  records later.

**Q: How does it know my taste?**
- **Say this:** It remembers the last 40 things you did. Opening a book counts 1, saving 3, reserving
  4, "not for me" counts minus 2.5, and older actions fade. Those books' word lists added together
  are your taste.
- **If he asks more:** Each older action is multiplied by 0.93, so the 10th most recent counts about
  half. This is the **Rocchio** method. It is kept in your browser cookie, so guests get it too and
  nothing personal is stored on the server.

**Q: How do you mix everything for "Picked for you"?**
- **Say this:** 55% your taste, 15% borrowed together, 5% book quality. The computer **found these
  weights itself** by trying 18 combinations and keeping the best on held-back data.
- **If he asks more:** That is grid search with a validation split. Then **MMR** makes the list
  varied, so you don't get six books from one series.

**Q: What is MMR?**
- **Say this:** When picking the next book, it must be good **and** different from the books already
  picked.
- **If he asks more:** Score = lambda x relevance minus (1 - lambda) x similarity to what was already
  chosen (Carbonell and Goldstein 1998).

**Q: How is book quality measured?**
- **Say this:** A fair rating: a book with three 5-star votes should not beat a book with 1,000 votes
  at 4.4. So few votes get pulled towards the average.
- **If he asks more:** **Bayesian average** with m = 25 imaginary average votes, mixed with how many
  people read it.

---

## 5. Ask the librarian

**Q: How does it understand a normal question?**
- **Say this:** Rules pick out the wishes: "short", "classic", "for a beginner", "like 1984", "not
  romance", learning style. What is left is the topic, which is searched.
- **If he asks more:** Tricky phrases are fixed first: "not too long" becomes short, "without maths"
  becomes beginner. Each wish is shown back as a chip, so a wrong guess is visible.

**Q: How does it rank the answers?**
- **Say this:** 62% how well it matches, 23% how good the book is, 15% your taste. Books that don't
  fit a wish (too long, too modern) are pushed down, not removed.
- **If he asks more:** Pushed down, not removed, so you still get the closest books if nothing fits
  perfectly. Weak matches (under 22% of the best) are dropped. Then MMR for variety.

**Q: What if I ask "what should I read next" or "based on what I like"?**
- **Say this:** It uses your history: the same engine as "Picked for you", leaving out books you
  already know. If you are new, it honestly says it doesn't know your taste yet.
- **If he asks more:** Before we fixed this, "what should I read next" searched for the word "next"
  and suggested *The Millionaire Next Door*. With a topic too ("space books I would like"), taste
  counts 35% instead of 15%.

**Q: What if the question is unclear, like "good book" or "asdfgh"?**
- **Say this:** It says it could not match it, shows well-loved books from different shelves, and asks
  for a subject, mood, length or a book you liked.

**Q: Why not just use ChatGPT or another chatbot?**
- **Say this:** A chatbot can **invent books** that the library doesn't have. Ours can only pick from
  the 511 real books, and every reason comes from the book's own data.
- **If he asks more:** Also no paid service, works offline, and fast.

---

## 6. Teacher's focus points

**Q: How do you match learning style?**
- **Say this:** Each book is tagged as teaching by doing, with pictures, through stories, or through
  big ideas, from its subjects and description. A matching style gets a small boost, not a filter.
- **If he asks more:** Only a nudge (other styles x 0.7), because research says learning styles are
  weak evidence (Pashler et al. 2008). Honest limit: only 20 picture-led books found.

**Q: How does it tell you where the book is?**
- **Say this:** Every book has a library call number (like 823 ORW) plus floor, aisle, bay and shelf,
  with a small map. The floor plan is demo data and labelled.
- **If he asks more:** Call number = Dewey-style subject number + first 3 letters of the first author's
  surname. Bay comes from the surname A to Z, like a real library.

---

## 7. Testing

**Q: How do you know the recommendations are good?**
- **Say this:** We hide each pretend student's last book and check if our system puts it in the top
  10. That is **hit rate @10**.
- **If he asks more:** Weights are tuned on the second-to-last book (validation) and the score is
  reported on the last book (test), so we never grade on data we tuned with. Also NDCG (how high the
  book appears), coverage (how much of the catalog gets recommended) and diversity.

**Q: What were the results?**
- **Say this:** Hybrid 21.5%, content only 25%, borrowed together 11.5%, most popular 5.4%. All beat
  simply showing popular books.
- **If he asks more:** Content beat our hybrid because the pretend students were made to choose by
  content, which gives it an advantage. We keep the hybrid because it covers more of the catalog,
  gives more varied lists, and will gain the most from real loan records.

---

## 8. Weak points (say them before he finds them)

Teachers respect this. Have these ready:
1. **Borrowing data is simulated**, and the simulation favours the content method.
2. **Word by word can't read phrases**: "a scary book for a rainy night" matched "night" in a TV-show
   name and got worse.
3. **EmbeddingGemma's settings were tuned on the same 20 questions** they were tested on.
4. **Reading questions uses hand-written rules**, so unusual phrasings can be missed.
5. **Learning style is guessed from keywords.**
6. **Floor plan and copies are demo data.**

**What we would do next:** real loan records, 20 new test questions tested once, two-word phrases in
EmbeddingGemma, and a small trained classifier for learning style.

---

## Words to know (one line each)

| Word | Simple meaning |
|---|---|
| BM25 | Search scoring: matching words, rare words and title words count more |
| IDF | How rare a word is across all books; rarer = more meaningful |
| TF-IDF | A word's weight in one book: frequent here, rare elsewhere |
| Embedding | A word turned into a list of numbers that captures its meaning |
| Cosine similarity | Do two arrows point the same way? 1 = same, 0 = unrelated |
| k-nearest neighbours (kNN) | Keep the k closest things |
| Centering | Subtract the average so the leftover differences show meaning |
| Hubness | A few points that look close to everything; centering fixes it |
| Collaborative filtering | Recommend from what similar people borrowed |
| Rocchio | Build your taste by adding up books you liked, minus books you disliked |
| Bayesian average | A fair rating that doesn't trust few votes |
| MMR | Pick good books that are also different from each other |
| Grid search | Try many weight combinations, keep the best |
| Validation / test split | Tune on one part, grade on another, so you don't cheat |
| Hit rate @10 | How often the hidden book lands in the top 10 |
