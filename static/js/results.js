/* Results: the catalog grid with filters, and the librarian's answer in Ask mode.
   The URL keeps the query, so a result can be refreshed or shared. */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const input = $("#q"), modeField = $('input[name="mode"]');
  const out = $("#results"), count = $("#count"), answerEl = $("#answer"), sortEl = $("#sort");
  let length = "", era = "", pool = [], terms = "", seq = 0;

  function seg(id, set) {
    $$("#" + id + " button").forEach((b) => b.addEventListener("click", () => {
      $$("#" + id + " button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      set(b.dataset.v); paint();
    }));
  }
  seg("f-length", (v) => (length = v));
  seg("f-era", (v) => (era = v));
  $$("#f-shelves input, #f-available, #f-rated").forEach((el) => el.addEventListener("change", paint));
  sortEl.addEventListener("change", paint);
  $(".filters-btn").addEventListener("click", (e) => e.currentTarget.setAttribute("aria-expanded", String($("#filters").classList.toggle("open"))));

  function filtered() {
    const shelves = $$("#f-shelves input:checked").map((i) => i.value);
    return pool.filter((b) =>
      (!shelves.length || shelves.includes(b.shelf)) &&
      (!length || (b.pages && (length === "short" ? b.pages < 300 : b.pages >= 300))) &&
      (!era || (b.year && (era === "classic" ? b.year < 1960 : b.year >= 1995))) &&
      (!$("#f-available").checked || b.available > 0) &&
      (!$("#f-rated").checked || (b.ratings >= 5 && b.rating >= 4)));
  }
  function sorted(list) {
    const k = sortEl.value, c = [...list];
    if (k === "rating") c.sort((a, b) => b.rating * Math.min(1, b.ratings / 20) - a.rating * Math.min(1, a.ratings / 20));
    if (k === "readers") c.sort((a, b) => b.ratings - a.ratings);
    if (k === "new") c.sort((a, b) => (b.year || 0) - (a.year || 0));
    if (k === "short") c.sort((a, b) => (a.pages || 9999) - (b.pages || 9999));
    return c;
  }
  function paint() {
    const list = sorted(filtered());
    const n = {};
    pool.forEach((b) => (n[b.shelf] = (n[b.shelf] || 0) + 1));
    $$("#f-shelves small[data-count]").forEach((s) => (s.textContent = n[s.dataset.count] || 0));
    count.textContent = list.length === pool.length ? `${list.length} books` : `${list.length} of ${pool.length} books after filters`;
    out.innerHTML = list.length
      ? list.map((b) => UI.card(b, { mark: terms ? (t) => UI.mark(t, terms) : null })).join("")
      : `<div class="empty" style="grid-column:1/-1"><b>Nothing on these shelves.</b>Try fewer filters, or switch to Ask and describe it.</div>`;
  }

  function understood(intent, topic) {
    const chips = [];
    if (topic.length) chips.push(["ph-tag", "Topic", topic.join(", ")]);
    // Words EmbeddingGemma found close in meaning: shown so the reader can see why a book matched.
    if ((intent.related || []).length) chips.push(["ph-link", "Also searched", intent.related.slice(0, 5).join(", ")]);
    if (intent.like) chips.push(["ph-heart", "Like", intent.like]);
    if (intent.mine) chips.push(["ph-user", "Using", "your saved and opened books"]);
    if (intent.length) chips.push(["ph-ruler", "Length", intent.length]);
    if (intent.era) chips.push(["ph-clock", "Era", intent.era]);
    if (intent.beginner) chips.push(["ph-plant", "Level", "beginner-friendly"]);
    if (intent.style) chips.push(["ph-lightbulb", "Learns", { "hands-on": "by doing", visual: "with pictures", story: "through stories", ideas: "through big ideas" }[intent.style]]);
    if (intent.avoid.length) chips.push(["ph-prohibit", "Avoid", intent.avoid.join(", ")]);
    return chips.map(([icon, k, v]) => `<span><i class="ph ${icon}"></i>${k}: <b>${UI.E(v)}</b></span>`).join("");
  }

  async function run(fresh) {
    const q = input.value.trim(), mode = modeField.value, mine = ++seq;
    const params = new URLSearchParams(location.search);
    q ? params.set("q", q) : params.delete("q");
    params.set("mode", mode);
    history.replaceState(null, "", "?" + params);
    if (mode === "ask" && q) {
      answerEl.innerHTML = `<div class="answer"><div class="answer-head"><span class="avatar"><i class="ph ph-sparkle"></i></span><div><b>The librarian</b><br><span>Reading your question</span></div></div><div class="thinking"><i></i><i></i><i></i> Looking through ${document.querySelectorAll("#f-shelves input").length} shelves</div></div>`;
      const [a] = await Promise.all([fetch("/api/ask?q=" + encodeURIComponent(q)).then((r) => r.json()), new Promise((r) => setTimeout(r, fresh ? 650 : 0))]);
      if (mine !== seq) return;
      const words = a.said.split(" ").map((w, n) => `<span class="w" style="--n:${n}">${UI.E(w)} </span>`).join("");
      answerEl.innerHTML = `<div class="answer">
        <div class="answer-head"><span class="avatar"><i class="ph ph-sparkle"></i></span><div><b>The librarian</b><br><span>You asked: "${UI.E(q)}"</span></div></div>
        <div class="understood">${understood(a.intent, a.topic)}</div>
        <p class="said">${words}</p>
        <div class="picks">${a.picks.map((b, n) => `<div class="pickcard" style="--n:${n}">
          <a href="${window.BOOK_URL}${encodeURIComponent(b.id)}" class="bcard" data-id="${UI.E(b.id)}">${UI.cover(b, true)}</a>
          <div><a href="${window.BOOK_URL}${encodeURIComponent(b.id)}"><b>${UI.E(b.title)}</b></a><div class="by">${UI.E(b.author)}${b.year ? ", " + b.year : ""}</div>
          ${b.reasons.slice(0, 2).map((r) => `<div class="why"><i class="ph ph-sparkle"></i><span>${UI.E(r)}</span></div>`).join("")}${b.where ? `<div class="where"><i class="ph ph-map-pin"></i>${UI.E(b.where)}</div>` : ""}${UI.score(b.parts, b.reasons.slice(2))}</div></div>`).join("")}</div>
        <p class="note">Picks come only from this library's catalog. Reasons are written from each book's own data.</p></div>`;
      pool = a.picks;
      terms = "";
    } else {
      answerEl.innerHTML = "";
      const shelf = new URLSearchParams(location.search).get("shelf") || "";
      const r = await fetch("/api/search?" + new URLSearchParams({ q, shelf: q ? "" : shelf })).then((x) => x.json());
      if (mine !== seq) return;
      pool = r.results;
      terms = q;
    }
    paint();
  }

  document.addEventListener("search:type", () => { if (modeField.value !== "ask") run(false); });
  document.addEventListener("search:submit", () => run(true));
  document.addEventListener("search:mode", () => { if (modeField.value === "search") run(false); });
  run(modeField.value === "ask");
})();
