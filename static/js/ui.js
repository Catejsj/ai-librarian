/* Shared pieces: book cards, the "why" line, the score breakdown, events, cover fallbacks. */
(function () {
  "use strict";
  const E = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // When a cover can't load (offline, missing), draw a simple typographic one instead.
  function fallback(img) {
    const [title, author] = (img.dataset.fallback || "|").split("|");
    const div = document.createElement("div");
    div.className = "fallback";
    div.innerHTML = `<span>${E(title)}</span><small>${E(author)}</small>`;
    img.replaceWith(div);
  }
  document.addEventListener("error", (e) => {
    if (e.target.tagName === "IMG" && e.target.dataset.fallback !== undefined) fallback(e.target);
  }, true);

  const cover = (b, eager) =>
    `<div class="cover"><img src="${E(b.cover)}" alt="" ${eager ? "" : 'loading="lazy"'} decoding="async" data-fallback="${E(b.title)}|${E(b.author)}"></div>`;

  function score(parts, more) {
    if (!parts) return "";
    const extra = (more || []).map((r) => `<div class="why"><i class="ph ph-dot-outline"></i><span>${E(r)}</span></div>`).join("");
    const rows = [["Your taste", parts.taste], ["Borrowed together", parts.together], ["Quality", parts.quality]];
    if (parts.match !== undefined) rows.unshift(["Matches question", parts.match]);
    return `<details class="how-scored"><summary><i class="ph ph-chart-bar"></i> How I scored it</summary><div class="score">${extra}${rows
      .map(([n, v]) => `<div class="srow"><span>${n}</span><span class="num">${Math.round((v || 0) * 100)}</span><span class="bar"><i style="--v:${Math.max(0, Math.min(1, v || 0)).toFixed(3)}"></i></span></div>`)
      .join("")}</div></details>`;
  }

  function card(b, opts = {}) {
    const why = (b.reasons || []).slice(0, 1).map((r) => `<div class="why"><i class="ph ph-sparkle"></i><span>${E(r)}</span></div>`).join("");
    const meta = opts.meta === false ? "" : `<div class="meta-row">${b.ratings ? `<span><span class="star">&#9733;</span> ${b.rating.toFixed(1)}</span>` : ""}${b.pages ? `<span>${b.pages} pages</span>` : ""}${b.available === 0 ? "<span>All out</span>" : ""}</div>`;
    const title = opts.mark ? opts.mark(b.title) : E(b.title);
    const by = opts.mark ? opts.mark(b.author) : E(b.author);
    return `<div class="bcard-wrap"><a class="bcard" href="${window.BOOK_URL}${encodeURIComponent(b.id)}" data-id="${E(b.id)}">${cover(b, opts.eager)}<div><b>${title}</b><div class="by">${by}</div></div></a>${meta}${why}${opts.score ? score(b.parts, (b.reasons || []).slice(1)) : ""}</div>`;
  }

  function send(kind, id) {
    return fetch("/api/event", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind, id }) }).then((r) => r.json());
  }

  // Cross-page morph: name only the clicked cover, so the book page's big cover grows out of it.
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a.bcard, a.irow");
    if (!a || e.metaKey || e.ctrlKey) return;
    const c = a.querySelector(".cover, img");
    if (c && a.dataset.id) c.style.viewTransitionName = "cover-" + a.dataset.id;
  });

  function mark(text, q) {
    const safe = E(text);
    const terms = String(q || "").toLowerCase().split(/[^a-z0-9]+/).filter((t) => t.length > 1);
    if (!terms.length) return safe;
    const re = new RegExp("\\b(" + terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")", "gi");
    return safe.replace(re, "<mark>$1</mark>");
  }

  window.UI = { E, cover, card, score, send, mark };
})();
