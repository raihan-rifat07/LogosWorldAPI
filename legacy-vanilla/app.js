/* LogosWorldAPI frontend — vanilla JS, no framework.
   UI pattern per UI-SPEC (MoeGallery-inspired, fresh implementation). */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const state = {
  categories: [],
  gallery: { mode: "category", category: "technology", q: "", page: 1, pages: 1,
             brands: [], loading: false, done: false, letter: "", sort: "az" },
  hero: { slides: [], idx: 0, timer: null, paused: false },
  modal: { slug: null, list: [], idx: -1, brand: null, format: "png",
           file: null, pushed: false, prefetchCache: new Map() },
};

async function api(path) {
  const r = await fetch(path);
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || ("HTTP " + r.status));
  }
  return r.json();
}
function esc(s) { return String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
function imgWithRetry(img, src) {
  let tries = 0, settled = false;
  const fail = () => {
    if (settled) return;
    settled = true;
    img.onerror = null;
    // Image could not be loaded (offline / host blocked / stalled): show
    // the brand initial instead of a blank tile. Honest fallback, not fake.
    const tile = img.closest(".tile, .slide-tile, .detail-preview");
    if (tile && !tile.querySelector(".img-fallback")) {
      img.style.display = "none";
      const fb = document.createElement("div");
      fb.className = "img-fallback";
      fb.textContent = (img.alt || "?").trim().charAt(0).toUpperCase();
      tile.appendChild(fb);
    }
  };
  img.onerror = () => {
    if (++tries <= 2) { setTimeout(() => { img.src = src; }, 260); return; }
    fail();
  };
  img.onload = () => { settled = true; img.classList.add("is-loaded"); };
  img.src = src;
  // stalled loads (no error event) fall back after 8 s
  setTimeout(() => { if (!img.complete || img.naturalWidth === 0) fail(); }, 8000);
}

/* ---------------- categories ---------------- */
async function loadCategories() {
  try {
    const d = await api("/api/categories");
    state.categories = d.categories.filter(c => c.slug);
  } catch (e) { state.categories = []; }
  const chips = $("#category-chips");
  chips.innerHTML = state.categories.length
    ? state.categories.map(c => `<a class="chip" href="#/gallery?cat=${esc(c.slug)}">${esc(c.name)}</a>`).join("")
    : "Categories could not be loaded — the upstream site may be unreachable.";
  const sel = $("#filter-category");
  sel.innerHTML = state.categories.map(c =>
    `<option value="${esc(c.slug)}"${c.slug === state.gallery.category ? " selected" : ""}>${esc(c.name)}</option>`).join("");
}

/* ---------------- hero slideshow ---------------- */
async function loadHero() {
  let slides = [];
  try { slides = (await api("/api/top")).logos || []; } catch (e) {}
  if (!slides.length) { try { slides = (await api("/api/new")).logos || []; } catch (e) {} }
  state.hero.slides = slides.filter(s => s.thumb);
  if (!state.hero.slides.length) {
    $("#hero-name").textContent = "Top logos could not be loaded.";
    return;
  }
  const rail = $("#hero-rail");
  rail.innerHTML = state.hero.slides.map((s, i) =>
    `<div class="home-slide-thumb" data-i="${i}" style="--home-film-delay:${Math.min(i, 6) * 45}ms" title="${esc(s.name)}">
       <img alt="${esc(s.name)}" referrerpolicy="no-referrer" loading="lazy"></div>`).join("");
  $$(".home-slide-thumb", rail).forEach((t, i) => {
    imgWithRetry($("img", t), state.hero.slides[i].thumb);
    t.addEventListener("click", () => showSlide(i, true));
  });
  // drag + wheel-to-horizontal
  let drag = null;
  rail.addEventListener("pointerdown", e => { drag = { x: e.clientX, left: rail.scrollLeft, moved: 0 }; });
  rail.addEventListener("pointermove", e => { if (drag) { const dx = e.clientX - drag.x; drag.moved = Math.max(drag.moved, Math.abs(dx)); rail.scrollLeft = drag.left - dx; } });
  rail.addEventListener("pointerup", () => { drag = null; });
  rail.addEventListener("wheel", e => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { e.preventDefault(); rail.scrollBy({ left: e.deltaY, behavior: "smooth" }); } }, { passive: false });
  const step = () => Math.max(240, rail.clientWidth * 0.7);
  $("#rail-prev").onclick = () => rail.scrollBy({ left: -step(), behavior: "smooth" });
  $("#rail-next").onclick = () => rail.scrollBy({ left: step(), behavior: "smooth" });
  showSlide(0, false);
  startHeroTimer();
}
function showSlide(i, manual) {
  const slides = state.hero.slides;
  if (!slides.length) return;
  state.hero.idx = (i + slides.length) % slides.length;
  const s = slides[state.hero.idx];
  const img = $("#hero-img");
  imgWithRetry(img, s.thumb);
  img.alt = s.name;
  $("#hero-name").textContent = s.name + " Logo";
  $("#hero-backdrop").style.backgroundImage = `url("${s.thumb}")`;
  $$(".home-slide-thumb").forEach((t, j) => t.classList.toggle("active", j === state.hero.idx));
  const active = $(".home-slide-thumb.active");
  const rail = $("#hero-rail");
  if (active && rail) {
    // scroll the rail only — scrollIntoView would also scroll the window
    // and slide the hero title under the sticky nav on mobile
    rail.scrollTo({ left: active.offsetLeft - rail.clientWidth / 2 + active.clientWidth / 2, behavior: "smooth" });
  }
  if (manual) startHeroTimer();
}
function startHeroTimer() {
  clearTimeout(state.hero.timer);
  if (state.hero.paused) return;
  state.hero.timer = setTimeout(() => { showSlide(state.hero.idx + 1); startHeroTimer(); }, 5600);
}
$("#hero-prev").onclick = () => showSlide(state.hero.idx - 1, true);
$("#hero-next").onclick = () => showSlide(state.hero.idx + 1, true);
$("#hero-play").onclick = e => {
  state.hero.paused = !state.hero.paused;
  e.currentTarget.textContent = state.hero.paused ? "▶" : "❚❚";
  if (!state.hero.paused) startHeroTimer(); else clearTimeout(state.hero.timer);
};
$("#hero-frame").addEventListener("click", () => {
  const s = state.hero.slides[state.hero.idx];
  if (s) openModal(s.slug, state.hero.slides, state.hero.idx);
});

/* ---------------- gallery + justified masonry ---------------- */
function rowHeight() {
  const w = $("#masonry").clientWidth || window.innerWidth;
  return w <= 480 ? 132 : w <= 760 ? 150 : 180;
}
function renderMasonry(brands) {
  const box = $("#masonry");
  box.innerHTML = "";
  const W = box.clientWidth || 1200, gap = 4, rh = rowHeight();
  const RATIO = 120 / 67; // upstream thumbs are 120x67
  let row = [], sum = 0;
  const flush = (loose) => {
    if (!row.length) return;
    const avail = W - gap * (row.length - 1);
    const h = loose ? rh : Math.min(260, Math.max(90, Math.min(rh * 1.45, avail / sum)));
    const div = document.createElement("div");
    div.className = "masonry-row" + (loose ? " masonry-row--loose" : "");
    row.forEach(b => {
      const w = Math.round((loose ? rh : h) * RATIO);
      div.appendChild(cardEl(b, w, Math.round(loose ? rh : h)));
    });
    box.appendChild(div);
    row = []; sum = 0;
  };
  for (const b of brands) {
    if (sum * rh + gap * row.length >= W && row.length) flush(false);
    row.push(b); sum += RATIO;
  }
  flush(true);
}
function cardEl(b, w, h) {
  const a = document.createElement("a");
  a.className = "logo-card";
  a.style.width = w + "px"; a.style.height = h + "px";
  a.href = "#/brand/" + encodeURIComponent(b.slug);
  a.title = b.name + " Logo";
  a.innerHTML = `<div class="tile"><img alt="${esc(b.name)} Logo" referrerpolicy="no-referrer" loading="lazy"></div>
    <div class="cap">${esc(b.name)}</div>`;
  const img = $("img", a);
  if (b.thumb) imgWithRetry(img, b.thumb); else img.style.display = "none";
  a.addEventListener("click", e => {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1) return; // follow link
    e.preventDefault();
    openModal(b.slug, state.gallery.brands, state.gallery.brands.findIndex(x => x.slug === b.slug));
  });
  return a;
}
function applyLetterSort(brands) {
  let list = [...brands];
  if (state.gallery.letter) list = list.filter(b => b.name.toLowerCase().startsWith(state.gallery.letter));
  if (state.gallery.sort === "az") list.sort((a, b) => a.name.localeCompare(b.name));
  if (state.gallery.sort === "za") list.sort((a, b) => b.name.localeCompare(a.name));
  return list; // "newest" keeps upstream order
}
async function loadGalleryPage() {
  const g = state.gallery;
  if (g.loading || g.done) return;
  g.loading = true;
  $("#load-sentinel").textContent = "Loading more…";
  $("#gallery-error").hidden = true;
  try {
    let items = [];
    if (g.mode === "search") {
      const d = await api(`/api/search?q=${encodeURIComponent(g.q)}&page=${g.page}&per_page=48`);
      items = d.results || [];
      g.pages = Math.max(1, Math.ceil((d.total || 0) / 48));
      if (g.page >= g.pages || !items.length) g.done = true;
    } else {
      const d = await api(`/api/category/${encodeURIComponent(g.category)}?page=${g.page}`);
      items = d.brands || [];
      g.pages = d.pages || 1;
      if (g.page >= g.pages || !items.length) g.done = true;
    }
    g.brands.push(...items);
    g.page++;
    renderMasonry(applyLetterSort(g.brands));
    updateGalleryCount();
  } catch (e) {
    const err = $("#gallery-error");
    err.hidden = false;
    err.textContent = "Could not load logos: " + e.message + " — upstream (logos-world.net) may be unreachable. Please retry.";
    g.done = true;
  } finally {
    g.loading = false;
    $("#load-sentinel").textContent = g.done ? "End of results." : "Loading more…";
    $("#gallery-empty").hidden = state.gallery.brands.length > 0;
  }
}
function updateGalleryCount() {
  const shown = applyLetterSort(state.gallery.brands).length;
  $("#gallery-count").textContent = shown ? `${shown} logos` : "";
  $("#gallery-empty").hidden = shown > 0;
}
function resetGallery(mode, opts = {}) {
  const g = state.gallery;
  g.mode = mode; g.page = 1; g.pages = 1; g.brands = []; g.done = false; g.loading = false;
  if (mode === "category") g.category = opts.category || g.category;
  if (mode === "search") g.q = opts.q || "";
  $("#masonry").innerHTML = "";
  $("#gallery-title").textContent = mode === "search" ? `Results for “${g.q}”` : (catName(g.category) + " logos");
  $("#gallery-eyebrow").textContent = mode === "search" ? "Search" : "Gallery";
  $("#gallery-heading").textContent = mode === "search" ? "Search results" : catName(g.category);
  $("#filter-category").value = g.category;
  loadGalleryPage();
}
function catName(slug) {
  const c = state.categories.find(x => x.slug === slug);
  return c ? c.name : slug;
}
// infinite scroll sentinel
const sentinelObs = new IntersectionObserver(es => {
  if (es[0].isIntersecting && !$("#view-gallery").hidden) loadGalleryPage();
}, { rootMargin: "400px" });
sentinelObs.observe($("#load-sentinel"));
$("#load-sentinel").addEventListener("click", loadGalleryPage);
$("#filter-category").addEventListener("change", e => resetGallery("category", { category: e.target.value }));
$("#filter-sort").addEventListener("change", e => {
  state.gallery.sort = e.target.value;
  renderMasonry(applyLetterSort(state.gallery.brands)); updateGalleryCount();
});
$("#filter-reset").addEventListener("click", () => {
  state.gallery.letter = ""; state.gallery.sort = "az";
  $("#filter-sort").value = "az";
  $$("#letter-row button").forEach(b => b.classList.remove("active"));
  resetGallery("category", { category: state.gallery.category });
});
// letter filter A–Z + ALL
$("#letter-row").innerHTML = ["ALL", ..."ABCDEFGHIJKLMNOPQRSTUVWXYZ", ..."0123456789"].map(l =>
  `<button data-l="${l === "ALL" ? "" : l.toLowerCase()}" class="${l === "ALL" ? "active" : ""}">${l}</button>`).join("");
$$("#letter-row button").forEach(b => b.addEventListener("click", () => {
  $$("#letter-row button").forEach(x => x.classList.remove("active"));
  b.classList.add("active");
  state.gallery.letter = b.dataset.l;
  renderMasonry(applyLetterSort(state.gallery.brands)); updateGalleryCount();
}));
let resizeT;
window.addEventListener("resize", () => { clearTimeout(resizeT); resizeT = setTimeout(() => {
  if (state.gallery.brands.length) renderMasonry(applyLetterSort(state.gallery.brands));
}, 150); });

/* ---------------- detail modal ---------------- */
function prefetchNeighbours() {
  const m = state.modal;
  if (!m.list.length) return;
  const order = [1, 2, 3, -1, -2];
  let inflight = 0, qi = 0;
  const step = () => {
    while (inflight < 2 && qi < order.length) {
      const idx = m.idx + order[qi++];
      if (idx < 0 || idx >= m.list.length) continue;
      const slug = m.list[idx].slug;
      if (m.prefetchCache.has(slug)) continue;
      inflight++;
      api("/api/brand/" + encodeURIComponent(slug)).then(b => {
        if (m.prefetchCache.size >= 12) m.prefetchCache.delete(m.prefetchCache.keys().next().value);
        m.prefetchCache.set(slug, b);
      }).catch(() => {}).finally(() => { inflight--; step(); });
    }
  };
  step();
}
async function openModal(slug, list = [], idx = -1) {
  const m = state.modal;
  m.slug = slug; m.list = list || [];
  m.idx = idx >= 0 ? idx : m.list.findIndex(x => x.slug === slug);
  $("#detail-overlay").hidden = false;
  document.documentElement.style.overflow = "hidden";
  document.body.style.overflow = "hidden";
  $("#detail-meta").innerHTML = "<p class='sub'>Loading logo…</p>";
  $("#detail-img").removeAttribute("src");
  $("#detail-overlay").focus();
  if (!m.pushed) {
    history.pushState({ brand: slug }, "", "?brand=" + encodeURIComponent(slug) + location.hash);
    m.pushed = true;
  } else {
    history.replaceState({ brand: slug }, "", "?brand=" + encodeURIComponent(slug) + location.hash);
  }
  try {
    const brand = m.prefetchCache.get(slug) || await api("/api/brand/" + encodeURIComponent(slug));
    m.brand = brand; m.format = "png";
    m.file = pickDefaultFile(brand);
    renderModal(brand);
    prefetchNeighbours();
  } catch (e) {
    $("#detail-meta").innerHTML = `<h2>${esc(slug)}</h2><p class="error-state">Could not load this logo: ${esc(e.message)}</p>`;
  }
}
function pickDefaultFile(brand) {
  const png = brand.png?.files || [];
  if (!png.length) return (brand.svg?.files || [])[0] || null;
  return [...png].sort((a, b) => (b.width || 0) - (a.width || 0))[0];
}
function renderModal(brand) {
  const m = state.modal;
  const files = m.format === "png" ? (brand.png?.files || []) : (brand.svg?.files || []);
  if (!m.file || !files.some(f => f.file === m.file.file)) m.file = files[0] || null;
  const preview = m.file ? m.file.preview_url : (brand.emblem || "");
  const img = $("#detail-img");
  if (preview) imgWithRetry(img, preview);
  img.alt = brand.name + " Logo";
  const rows = files.map(f => `
    <button class="file-row ${m.file && f.file === m.file.file ? "selected" : ""}" data-file="${esc(f.file)}">
      <span>${esc(f.file)}</span>
      <span class="kb">${f.resolution ? esc(f.resolution) + " · " : ""}${f.size_kb != null ? f.size_kb + " KB" : ""}</span>
    </button>`).join("") || "<p class='sub' style='padding:12px'>No files of this format.</p>";
  $("#detail-meta").innerHTML = `
    <h2>${esc(brand.name)} Logo</h2>
    <p class="cat">${brand.category ? `<a href="#/gallery?cat=${esc(brand.category_slug || "")}">${esc(brand.category)}</a> · ` : ""}${brand.updated ? "Updated " + esc(brand.updated) : ""}</p>
    ${brand.overview ? `<p class="overview">${esc(brand.overview)}</p>` : ""}
    <table class="meta-table">
      <tr><td>PNG files</td><td>${(brand.png?.files || []).length}</td></tr>
      <tr><td>SVG files</td><td>${(brand.svg?.files || []).length}</td></tr>
      ${brand.tags?.length ? `<tr><td>Tags</td><td>${brand.tags.map(esc).join(", ")}</td></tr>` : ""}
    </table>
    <div class="format-tabs">
      <button data-fmt="png" class="${m.format === "png" ? "active" : ""}">PNG (${(brand.png?.files || []).length})</button>
      <button data-fmt="svg" class="${m.format === "svg" ? "active" : ""}">SVG (${(brand.svg?.files || []).length})</button>
    </div>
    <div class="file-list">${rows}</div>
    ${m.file ? `<a class="btn btn-primary download-btn" id="detail-download" href="${esc(m.file.download_url)}" download>Download ${esc(m.file.file)}</a>` : ""}
    <a class="source-link" href="${esc(brand.source_url)}" target="_blank" rel="noopener">View on logos-world.net ↗</a>
    <p class="trademark">${esc(brand.trademark_notice || "")}</p>`;
  $$(".format-tabs button", $("#detail-meta")).forEach(b => b.addEventListener("click", () => {
    m.format = b.dataset.fmt; renderModal(brand);
  }));
  $$(".file-row", $("#detail-meta")).forEach(b => b.addEventListener("click", () => {
    m.file = files.find(f => f.file === b.dataset.file) || m.file;
    renderModal(brand);
  }));
  $("#detail-prev").style.visibility = m.idx > 0 ? "visible" : "hidden";
  $("#detail-next").style.visibility = m.idx >= 0 && m.idx < m.list.length - 1 ? "visible" : "hidden";
}
function closeModal(fromPop) {
  const m = state.modal;
  if ($("#detail-overlay").hidden) return;
  $("#detail-overlay").hidden = true;
  document.documentElement.style.overflow = "";
  document.body.style.overflow = "";
  m.slug = null; m.brand = null;
  if (m.pushed && !fromPop) { m.pushed = false; history.back(); return; }
  if (m.pushed && fromPop) m.pushed = false;
  if (!fromPop) history.replaceState(null, "", location.pathname + location.hash);
}
$("#detail-close").addEventListener("click", () => closeModal(false));
$("#detail-overlay").addEventListener("click", e => {
  if (e.target !== $("#detail-overlay")) return;
  const edge = Math.max(24, Math.min(window.innerWidth * 0.08, 168));
  if (e.clientX <= edge || e.clientX >= window.innerWidth - edge) closeModal(false);
});
$("#detail-prev").addEventListener("click", () => navModal(-1));
$("#detail-next").addEventListener("click", () => navModal(1));
function navModal(d) {
  const m = state.modal;
  const n = m.idx + d;
  if (n < 0 || n >= m.list.length) return;
  openModal(m.list[n].slug, m.list, n);
}
document.addEventListener("keydown", e => {
  if ($("#detail-overlay").hidden) return;
  if (e.key === "Escape") { e.preventDefault(); closeModal(false); }
  if (e.key === "ArrowLeft") { e.preventDefault(); navModal(-1); }
  if (e.key === "ArrowRight") { e.preventDefault(); navModal(1); }
});
// swipe on panel
let swipe = null;
$("#detail-panel").addEventListener("pointerdown", e => { swipe = { x: e.clientX, y: e.clientY }; });
$("#detail-panel").addEventListener("pointerup", e => {
  if (!swipe) return;
  const dx = e.clientX - swipe.x, dy = e.clientY - swipe.y;
  swipe = null;
  if (Math.abs(dx) >= 56 && Math.abs(dx) > Math.abs(dy) * 1.25) navModal(dx < 0 ? 1 : -1);
});
window.addEventListener("popstate", () => {
  if (!$("#detail-overlay").hidden) closeModal(true);
  route();
});

/* ---------------- router ---------------- */
$("#nav-search-form").addEventListener("submit", e => {
  e.preventDefault();
  const q = $("#nav-search").value.trim();
  if (q) location.hash = "#/search?q=" + encodeURIComponent(q);
});
function route() {
  const hash = location.hash || "#/";
  const [path, query] = hash.slice(2).split("?");
  const params = new URLSearchParams(query || "");
  $$(".nav-links a").forEach(a => a.classList.toggle("active",
    (path === "" && a.dataset.nav === "home") || (path === "gallery" && a.dataset.nav === "gallery")));
  if (path.startsWith("brand/")) {
    const slug = decodeURIComponent(path.slice(6));
    if (state.modal.slug !== slug) openModal(slug, state.gallery.brands);
    $("#view-home").hidden = true; $("#view-gallery").hidden = false;
    return;
  }
  if (path === "search") {
    $("#view-home").hidden = true; $("#view-gallery").hidden = false;
    const q = params.get("q") || "";
    if (state.gallery.mode !== "search" || state.gallery.q !== q) resetGallery("search", { q });
    return;
  }
  if (path === "gallery") {
    $("#view-home").hidden = true; $("#view-gallery").hidden = false;
    const cat = params.get("cat");
    if (cat && cat !== state.gallery.category) resetGallery("category", { category: cat });
    else if (state.gallery.mode !== "category") resetGallery("category", { category: state.gallery.category });
    else if (!state.gallery.brands.length) loadGalleryPage();
    return;
  }
  $("#view-home").hidden = false; $("#view-gallery").hidden = true;
}
window.addEventListener("hashchange", route);

/* ---------------- boot ---------------- */
(async function boot() {
  await loadCategories();
  await loadHero();
  // new-logos strip
  try {
    const d = await api("/api/new");
    const items = (d.logos || []).slice(0, 12);
    $("#new-strip").innerHTML = items.length
      ? `<div class="chip-row">${items.map(b => `<a class="chip" href="#/brand/${esc(b.slug)}">${esc(b.name)}</a>`).join("")}</div>`
      : "<span class='sub'>No new logos right now.</span>";
    $$("#new-strip a").forEach(a => a.addEventListener("click", e => {
      e.preventDefault();
      const slug = a.getAttribute("href").split("/").pop();
      openModal(slug, items, items.findIndex(x => x.slug === slug));
    }));
  } catch (e) { $("#new-strip").innerHTML = "<span class='sub'>New logos could not be loaded.</span>"; }
  // deep link ?brand=
  const brandParam = new URLSearchParams(location.search).get("brand");
  route();
  if (brandParam) openModal(brandParam, state.gallery.brands);
  else if (!state.gallery.brands.length && !$("#view-gallery").hidden) loadGalleryPage();
})();
