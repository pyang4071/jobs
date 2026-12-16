const PAGE = 200;
const $ = (id) => document.getElementById(id);
const els = { q: $("q"), loc: $("loc"), age: $("age"), remote: $("remote") };

let jobs = [];
let shown = PAGE;

function ago(ts) {
  const s = Date.now() / 1000 - ts;
  if (s < 3600) return `${Math.max(1, Math.round(s / 60))}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  return `${Math.round(s / 86400)}d ago`;
}

function esc(str) {
  return String(str).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function safeUrl(url) {
  return /^https?:\/\//i.test(url) ? url : "#";
}

function filtered() {
  const q = els.q.value.trim().toLowerCase();
  const locTerms = els.loc.value.toLowerCase().split(",").map((t) => t.trim()).filter(Boolean)
    .map((t) => new RegExp(`\\b${t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`));
  const days = Number(els.age.value);
  const cutoff = days ? Date.now() / 1000 - days * 86400 : 0;
  const remote = els.remote.checked;

  return jobs.filter((j) => {
    if (j.date_posted < cutoff) return false;
    if (q && !j._text.includes(q)) return false;
    if (remote && !j._loc.includes("remote")) return false;
    if (locTerms.length && !locTerms.some((re) => re.test(j._loc))) return false;
    return true;
  });
}

function render(resetPage = true) {
  if (resetPage) shown = PAGE;
  const list = filtered();
  const now = Date.now() / 1000;
  $("count").textContent = `${list.length.toLocaleString()} jobs`;
  $("rows").innerHTML = list.slice(0, shown).map((j) => `
    <tr>
      <td class="company">${esc(j.company)}</td>
      <td>${esc(j.title)}${j.sponsorship.includes("Sponsor") && !/no/i.test(j.sponsorship) ? " 🛂" : ""}</td>
      <td class="loc">${esc(j.locations.join(" · ") || "—")}</td>
      <td class="posted ${now - j.date_posted < 86400 ? "new" : ""}">${ago(j.date_posted)}</td>
      <td class="src">${esc(j.sources.join(", "))}</td>
      <td><a class="apply" href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">Apply</a></td>
    </tr>`).join("");
  $("more").hidden = list.length <= shown;
  saveFilters();
}

function saveFilters() {
  const p = new URLSearchParams();
  if (els.q.value) p.set("q", els.q.value);
  if (els.loc.value) p.set("loc", els.loc.value);
  if (els.age.value !== "7") p.set("age", els.age.value);
  if (els.remote.checked) p.set("remote", "1");
  history.replaceState(null, "", p.toString() ? `?${p}` : location.pathname);
}

function loadFilters() {
  const p = new URLSearchParams(location.search);
  els.q.value = p.get("q") || "";
  els.loc.value = p.get("loc") || "";
  if (p.has("age")) els.age.value = p.get("age");
  els.remote.checked = p.get("remote") === "1";
}

async function init() {
  loadFilters();
  const data = await (await fetch("jobs.json", { cache: "no-cache" })).json();
  jobs = data.jobs.map((j) => ({
    ...j,
    _text: `${j.company} ${j.title}`.toLowerCase(),
    _loc: j.locations.join(" | ").toLowerCase(),
  }));
  const updated = new Date(data.updated * 1000).toLocaleString();
  $("meta").textContent = `${jobs.length.toLocaleString()} open listings · updated ${updated}` +
    (data.failed.length ? ` · couldn't reach: ${data.failed.join(", ")}` : "");
  $("sources").innerHTML = "Data from " + data.sources
    .map((s) => `<a href="${esc(s.repo)}" target="_blank" rel="noopener">${esc(s.name)}</a>`).join(", ") +
    ". 🛂 = sponsorship offered.";

  for (const el of [els.q, els.loc]) el.addEventListener("input", () => render());
  for (const el of [els.age, els.remote]) el.addEventListener("change", () => render());
  $("more").addEventListener("click", () => { shown += PAGE; render(false); });
  render();
}

init().catch((e) => { $("meta").textContent = `Failed to load jobs: ${e.message}`; });
