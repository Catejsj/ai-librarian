/* Every page: theme switch, toasts, entry motion, and the search bar
   (instant results from the server while typing, keyboard control, Search / Ask modes). */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  function themeIcon() {
    const dark = document.documentElement.dataset.theme === "dark";
    $$("[data-theme-toggle] i").forEach((i) => (i.className = "ph " + (dark ? "ph-sun" : "ph-moon")));
  }
  $$("[data-theme-toggle]").forEach((b) => b.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    const apply = () => { document.documentElement.dataset.theme = next; localStorage.setItem("theme", next); themeIcon(); };
    document.startViewTransition ? document.startViewTransition(apply) : apply();
  }));
  themeIcon();

  $$(".toast").forEach((t) => {
    const close = () => { t.classList.add("leaving"); setTimeout(() => t.remove(), 200); };
    $("[data-dismiss]", t).addEventListener("click", close);
    setTimeout(close, 5000);
  });

  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -6% 0px" });
  window.observeReveal = (root = document) => $$(".reveal:not(.in)", root).forEach((el) => io.observe(el));
  window.observeReveal();

  /* ---------- search bar ---------- */
  const form = $("[data-search]");
  if (!form) return;
  const input = $("#q", form), list = $("#instant", form), modeField = $('input[name="mode"]', form);
  const onResults = !!$("#results");
  const HINT = { search: "Title, author, subject, even with a typo", ask: "Describe it: \"a short sci-fi book, not too dark\"" };
  let active = -1, timer = 0, seq = 0;

  function setMode(mode) {
    modeField.value = mode;
    $$(".mode", form).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
    input.placeholder = HINT[mode];
    $(".core > i", form).className = "ph " + (mode === "ask" ? "ph-sparkle" : "ph-magnifying-glass");
    close();
    document.dispatchEvent(new CustomEvent("search:mode"));
  }
  $$(".mode", form).forEach((b) => b.addEventListener("click", () => { setMode(b.dataset.mode); input.focus(); }));
  setMode(modeField.value || "search");

  function close() { list.classList.remove("open"); active = -1; input.setAttribute("aria-expanded", "false"); }

  function paint(results, total, q) {
    const rows = results.slice(0, 6);
    list.innerHTML = rows.length
      ? rows.map((b, i) => `<a class="irow" role="option" id="opt-${i}" aria-selected="false" data-id="${UI.E(b.id)}" href="${window.BOOK_URL}${encodeURIComponent(b.id)}">
          <img src="${UI.E(b.cover)}" alt="" data-fallback="${UI.E(b.title)}|${UI.E(b.author)}">
          <div><b>${UI.mark(b.title, q)}</b><span>${UI.mark(b.author, q)}</span></div><span>${UI.E(b.shelf)}</span></a>`).join("") +
        `<div class="ifoot"><span>${total} ${total === 1 ? "book" : "books"}</span><span><kbd>Enter</kbd> to see all</span></div>`
      : `<div class="ifoot" style="border:0;margin:0">Nothing matches "${UI.E(q)}". Try fewer words, or ask the librarian.</div>`;
    list.classList.add("open");
    input.setAttribute("aria-expanded", "true");
    active = -1;
  }
  function select(i) {
    const opts = $$(".irow", list);
    if (!opts.length) return;
    active = (i + opts.length) % opts.length;
    opts.forEach((o, k) => o.setAttribute("aria-selected", String(k === active)));
    input.setAttribute("aria-activedescendant", opts[active].id);
  }

  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const q = input.value.trim();
      if (onResults) return document.dispatchEvent(new CustomEvent("search:type"));
      if (modeField.value === "ask" || q.length < 2) return close();
      const mine = ++seq;
      const r = await fetch("/api/search?q=" + encodeURIComponent(q)).then((x) => x.json());
      if (mine === seq) paint(r.results, r.total, q);
    }, 110);
  });
  input.addEventListener("keydown", (e) => {
    const open = list.classList.contains("open");
    if (e.key === "ArrowDown" && open) { e.preventDefault(); select(active + 1); }
    else if (e.key === "ArrowUp" && open) { e.preventDefault(); select(active - 1); }
    else if (e.key === "Enter" && active >= 0) { e.preventDefault(); $$(".irow", list)[active].click(); }
    else if (e.key === "Escape") { if (open) close(); else input.value = ""; }
  });
  form.addEventListener("submit", (e) => {
    if (!input.value.trim()) { e.preventDefault(); input.focus(); }
    else if (onResults) { e.preventDefault(); close(); document.dispatchEvent(new CustomEvent("search:submit")); }
  });
  document.addEventListener("click", (e) => { if (!form.contains(e.target)) close(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); input.focus(); input.select(); }
  });
  $$("[data-ask]").forEach((c) => c.addEventListener("click", () => location.assign("/search?" + new URLSearchParams({ q: c.dataset.ask, mode: "ask" }))));
})();
