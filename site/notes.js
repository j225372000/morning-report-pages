/* Client-side archive: no network, no credentials, no external libraries. */
(function () {
  "use strict";
  function normalize(value) {
    return String(value || "").normalize("NFKC").toLocaleLowerCase("zh-TW");
  }
  function matches(note, filters) {
    const tokens = normalize(filters.query).trim().split(/\s+/u).filter(Boolean);
    const haystack = normalize(note.search);
    return (!filters.mode || note.mode === filters.mode) &&
      (!filters.tag || note.tags.includes(filters.tag)) &&
      tokens.every(token => haystack.includes(token));
  }
  function compare(a, b, sort) {
    const key = sort === "updated-desc" ? "updated" : "created";
    const direction = sort === "created-asc" ? 1 : -1;
    return direction * (a[key] - b[key]) || a.id.localeCompare(b.id);
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = { normalize, matches, compare };
  }
  if (typeof document === "undefined") return;
  const form = document.getElementById("notes-filters");
  const list = document.getElementById("notes-list");
  if (!form || !list) return;
  const query = document.getElementById("notes-query");
  const mode = document.getElementById("notes-mode");
  const tag = document.getElementById("notes-tag");
  const sort = document.getElementById("notes-sort");
  const count = document.getElementById("notes-count");
  const empty = document.getElementById("notes-empty");
  const entries = Array.from(list.children, node => ({
    node, id: node.dataset.noteId, mode: node.dataset.mode,
    tags: JSON.parse(node.dataset.tags), search: node.dataset.search,
    created: Number(node.dataset.created), updated: Number(node.dataset.updated)
  }));
  const params = new URLSearchParams(location.search);
  query.value = params.get("q") || "";
  function selectIfValid(el, value) {
    if (Array.from(el.options).some(o => o.value === value)) el.value = value;
  }
  selectIfValid(mode, params.get("mode"));
  selectIfValid(tag, params.get("tag"));
  selectIfValid(sort, params.get("sort"));
  function update() {
    const filters = {query: query.value, mode: mode.value, tag: tag.value};
    const ordered = [...entries].sort((a,b) => compare(a,b,sort.value));
    let visible = 0;
    for (const item of ordered) {
      const show = matches(item, filters);
      item.node.hidden = !show;
      if (show) visible++;
      list.appendChild(item.node);
    }
    count.textContent = "顯示 " + visible + " / " + entries.length + " 篇筆記";
    empty.hidden = visible !== 0;
    const url = new URL(location.href);
    for (const [k,v] of Object.entries({q:query.value,mode:mode.value,tag:tag.value,sort:sort.value === "updated-desc" ? "" : sort.value})) {
      if (v) url.searchParams.set(k,v); else url.searchParams.delete(k);
    }
    if (url.href !== location.href) history.replaceState(null,"",url);
  }
  form.addEventListener("submit", event => {event.preventDefault();update();});
  form.addEventListener("input", update);
  form.addEventListener("change", update);
  form.addEventListener("reset", () => setTimeout(update,0));
  list.addEventListener("click", event => {
    const link = event.target.closest("a.notes-tag");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    selectIfValid(tag,new URL(link.href).searchParams.get("tag"));
    update();
  });
  form.hidden = false;
  update();
}());
