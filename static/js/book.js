/* Book page: the 3D book that follows the pointer, its spine coloured from its own cover,
   save / not-for-me feedback that teaches the recommender, and the two "more like this" rows. */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const id = window.BOOK_ID;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // tilt: a calm follow, never a jump
  const tilt = $("[data-tilt]"), obj = tilt && $(".obj", tilt);
  if (tilt && !still) {
    tilt.addEventListener("pointermove", (e) => {
      const r = tilt.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      obj.style.setProperty("--ry", (-22 + x * 26).toFixed(1) + "deg");
      obj.style.setProperty("--rx", (4 - y * 14).toFixed(1) + "deg");
    });
    tilt.addEventListener("pointerleave", () => { obj.style.removeProperty("--ry"); obj.style.removeProperty("--rx"); });
  }

  // spine colour: the average colour of the cover's left edge (covers are served with CORS)
  const face = $(".face img");
  if (face) {
    const probe = new Image();
    probe.crossOrigin = "anonymous";
    probe.onload = () => {
      try {
        const c = document.createElement("canvas");
        c.width = 8; c.height = 32;
        const g = c.getContext("2d");
        g.drawImage(probe, 0, 0, probe.naturalWidth * 0.08, probe.naturalHeight, 0, 0, 8, 32);
        const d = g.getImageData(0, 0, 8, 32).data;
        let r = 0, gg = 0, b = 0;
        for (let i = 0; i < d.length; i += 4) { r += d[i]; gg += d[i + 1]; b += d[i + 2]; }
        const n = d.length / 4;
        obj.style.setProperty("--spine", `rgb(${(r / n) | 0}, ${(gg / n) | 0}, ${(b / n) | 0})`);
      } catch (_) { /* a cover without CORS keeps the default spine */ }
    };
    probe.src = face.src;
  }

  const save = $("[data-save]");
  save && save.addEventListener("click", async () => {
    const on = save.getAttribute("aria-pressed") !== "true";
    await UI.send(on ? "save" : "unsave", id);
    save.setAttribute("aria-pressed", String(on));
    $("span", save).textContent = on ? "Saved" : "Save";
    $("i", save).className = "ph" + (on ? "-fill" : "") + " ph-heart";
  });
  const no = $("[data-dislike]");
  no && no.addEventListener("click", async () => {
    await UI.send("dislike", id);
    no.disabled = true;
    no.innerHTML = '<i class="ph ph-check"></i> Noted, fewer like this';
  });

  fetch("/api/similar/" + encodeURIComponent(id)).then((r) => r.json()).then((r) => {
    $("[data-similar]").innerHTML = r.similar.map((b) => UI.card(b, { score: true })).join("");
    if (r.alsoBorrowed.length) $("[data-also]").innerHTML = r.alsoBorrowed.map((b) => UI.card(b, {})).join("");
    else $("[data-also-wrap]").hidden = true;
  });
  $("[data-back]").addEventListener("click", (e) => { if (history.length > 1) { e.preventDefault(); history.back(); } });
})();
