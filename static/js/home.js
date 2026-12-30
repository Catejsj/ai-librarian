/* Home: "Picked for you". With no history the reader picks three books (cold start);
   after that the server's hybrid recommender fills three rows, each pick with its reason. */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const root = $("[data-recs]");
  const body = $("[data-recs-body]", root);
  const title = $("[data-recs-title]", root), sub = $("[data-recs-sub]", root), reset = $("[data-reset]", root);
  const because = $("[data-because]"), different = $("[data-different]");
  const NEED = 3;

  async function showPicker() {
    title.textContent = "Start with three books you liked";
    sub.textContent = "No history yet, so tell the librarian your taste. Pick any three, it learns the rest as you browse.";
    reset.hidden = true;
    because.hidden = different.hidden = true;
    const { books } = await fetch("/api/pickers").then((r) => r.json());
    body.innerHTML = `<div class="picker">
      <div class="picker-grid">${books.map((b) => `<button class="pick" type="button" data-id="${UI.E(b.id)}" aria-pressed="false" title="${UI.E(b.title)} by ${UI.E(b.author)}">
        ${UI.cover(b)}<span class="tick"><i class="ph ph-check"></i></span><small>${UI.E(b.title)}</small></button>`).join("")}</div>
      <div class="picker-foot"><span class="fine" data-count>Pick ${NEED} books</span>
        <button class="btn btn-primary" type="button" data-go disabled>Show my picks <span class="btn-arrow"><i class="ph ph-arrow-right"></i></span></button></div></div>`;
    const chosen = new Set();
    const grid = $(".picker-grid", body), go = $("[data-go]", body), count = $("[data-count]", body);
    grid.addEventListener("click", (e) => {
      const p = e.target.closest(".pick");
      if (!p) return;
      const id = p.dataset.id;
      chosen.has(id) ? chosen.delete(id) : chosen.add(id);
      p.setAttribute("aria-pressed", String(chosen.has(id)));
      grid.classList.toggle("pick-dim", chosen.size > 0);
      const left = NEED - chosen.size;
      count.textContent = left > 0 ? `Pick ${left} more` : `${chosen.size} picked. Ready when you are.`;
      go.disabled = chosen.size < NEED;
    });
    go.addEventListener("click", async () => {
      go.disabled = true;
      for (const id of chosen) await UI.send("pick", id);
      load();
    });
  }

  function row(items, opts) {
    return `<div class="row wide">${items.map((b) => UI.card(b, opts)).join("")}</div>`;
  }

  async function load() {
    body.innerHTML = `<div class="row wide">${'<div class="skeleton"></div>'.repeat(7)}</div>`;
    const r = await fetch("/api/recommend?k=14").then((x) => x.json());
    if (!r.personal) return showPicker();
    title.textContent = "Based on what you've been reading";
    sub.textContent = "Each pick says why. Open \"How I scored it\" to see the numbers behind it.";
    reset.hidden = false;
    body.innerHTML = row(r.forYou, { score: true, reasons: 2 });
    if (r.because && r.because.items.length) {
      because.hidden = false;
      $("[data-because-title]", because).textContent = r.because.book.title;
      $("[data-because-row]", because).innerHTML = r.because.items.map((b) => UI.card(b, {})).join("");
    }
    if (r.different.length) {
      different.hidden = false;
      $("[data-different-row]", different).innerHTML = r.different.map((b) => UI.card(b, {})).join("");
    }
  }

  reset.addEventListener("click", async () => { await fetch("/api/reset", { method: "POST" }); showPicker(); });
  load();
})();
