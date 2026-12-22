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
      (!filters.domain || (note.mode === "general" && note.domain === filters.domain)) &&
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
  const modeButtons = Array.from(form.querySelectorAll("[data-mode-choice]"));
  const domainButtons = Array.from(form.querySelectorAll("[data-domain-choice]"));
  const domainPanel = document.getElementById("notes-domains");
  if (!modeButtons.length || !domainPanel) return;
  const modeValues = new Set(modeButtons.map(b => b.dataset.modeChoice));
  const domainValues = new Set(domainButtons.map(b => b.dataset.domainChoice));
  let selectedMode = "", selectedDomain = "";
  const tag = document.getElementById("notes-tag");
  const sort = document.getElementById("notes-sort");
  const count = document.getElementById("notes-count");
  const empty = document.getElementById("notes-empty");
  const entries = Array.from(list.children, node => ({
    node, id: node.dataset.noteId, mode: node.dataset.mode, domain: node.dataset.domain || "",
    tags: JSON.parse(node.dataset.tags), search: node.dataset.search,
    created: Number(node.dataset.created), updated: Number(node.dataset.updated)
  }));
  const params = new URLSearchParams(location.search);
  query.value = params.get("q") || "";
  function selectIfValid(el, value) {
    if (Array.from(el.options).some(o => o.value === value)) el.value = value;
  }
  if (modeValues.has(params.get("mode"))) selectedMode = params.get("mode");
  const requestedDomain = params.get("domain");
  if (requestedDomain && domainValues.has(requestedDomain) && (!selectedMode || selectedMode === "general")) {
    selectedMode = "general";
    selectedDomain = requestedDomain;
  }
  selectIfValid(tag, params.get("tag"));
  selectIfValid(sort, params.get("sort"));
  function update() {
    if (selectedMode !== "general") selectedDomain = "";
    domainPanel.hidden = selectedMode !== "general";
    for (const button of modeButtons) button.setAttribute("aria-pressed", String(button.dataset.modeChoice === selectedMode));
    for (const button of domainButtons) button.setAttribute("aria-pressed", String(button.dataset.domainChoice === selectedDomain));
    const filters = {query: query.value, mode: selectedMode, domain: selectedDomain, tag: tag.value};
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
    for (const [k,v] of Object.entries({q:query.value,mode:selectedMode,domain:selectedDomain,tag:tag.value,sort:sort.value === "updated-desc" ? "" : sort.value})) {
      if (v) url.searchParams.set(k,v); else url.searchParams.delete(k);
    }
    if (url.href !== location.href) history.replaceState(null,"",url);
  }
  form.addEventListener("submit", event => {event.preventDefault();update();});
  form.addEventListener("input", update);
  form.addEventListener("change", update);
  form.addEventListener("reset", () => { selectedMode = ""; selectedDomain = ""; setTimeout(update,0); });
  for (const button of modeButtons) button.addEventListener("click", () => {
    selectedMode = button.dataset.modeChoice;
    selectedDomain = "";
    update();
  });
  for (const button of domainButtons) button.addEventListener("click", () => {
    selectedMode = "general";
    selectedDomain = button.dataset.domainChoice;
    update();
  });
  list.addEventListener("click", event => {
    const link = event.target.closest("a.notes-tag, a.notes-domain-label");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const linkParams = new URL(link.href).searchParams;
    if (link.classList.contains("notes-domain-label")) {
      const value = linkParams.get("domain");
      if (!domainValues.has(value)) return;
      selectedMode = "general";
      selectedDomain = value;
    } else {
      selectIfValid(tag,linkParams.get("tag"));
    }
    update();
  });
  form.hidden = false;
  update();
}());
