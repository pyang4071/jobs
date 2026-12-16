"""Fetch new-grad job listings from several GitHub repos and merge them into docs/jobs.json.

Sources are listed in sources.json. Two formats are supported:
  simplify_json   - the listings.json file used by SimplifyJobs-style repos
  markdown_table  - README tables with Company / Role / Location / Apply / Posted-or-Age columns

Standard library only, so the GitHub Action needs no pip install.
"""

import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from classify import regions_for, role_for

ROOT = Path(__file__).resolve().parent.parent
SOURCES_FILE = ROOT / "sources.json"
OUTPUT_FILE = ROOT / "docs" / "jobs.json"

MAX_AGE_DAYS = 120  # drop listings older than this to keep the page fast
INTERN_RE = re.compile(r"\bintern(ship)?s?\b|\bco-?op\b", re.I)

NOW = int(time.time())


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "new-grad-job-aggregator"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")


# ---------- simplify_json ----------

def parse_simplify_json(text, source):
    jobs = []
    for item in json.loads(text):
        if not item.get("active") or not item.get("is_visible", True):
            continue
        jobs.append({
            "company": item.get("company_name", "").strip(),
            "title": item.get("title", "").strip(),
            "locations": [l.strip() for l in item.get("locations") or [] if l.strip()],
            "url": item.get("url", ""),
            "date_posted": int(item.get("date_posted") or item.get("date_updated") or NOW),
            "sponsorship": item.get("sponsorship", ""),
            "category": item.get("category"),
            "source": source,
        })
    return jobs


# ---------- markdown_table ----------

AGE_UNITS = {"m": 60, "min": 60, "h": 3600, "d": 86400, "w": 7 * 86400, "mo": 30 * 86400, "y": 365 * 86400}
AGE_RE = re.compile(r"(\d+)\s*(mo|min|m|h|d|w|y)\b", re.I)
HREF_RE = re.compile(r'href="([^"]+)"|\]\((https?://[^)\s]+)\)')
TAG_RE = re.compile(r"<[^>]+>")


def clean_cell(cell):
    text = TAG_RE.sub(" ", cell)
    text = re.sub(r"\*\*|__|`", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return " ".join(html.unescape(text).split())


def parse_age(cell):
    """'11m', '2d', '1mo', 'First seen 2d', '0d' -> unix timestamp."""
    match = AGE_RE.search(clean_cell(cell))
    if not match:
        return None
    n, unit = int(match.group(1)), match.group(2).lower()
    return NOW - n * AGE_UNITS[unit]


def find_col(headers, *names):
    for i, h in enumerate(headers):
        if any(name in h for name in names):
            return i
    return None


def parse_markdown_table(text, source):
    jobs = []
    headers = None
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            headers = None
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if headers is None:
            headers = [clean_cell(c).lower() for c in cells]
            cols = {
                "company": find_col(headers, "company"),
                "title": find_col(headers, "role", "position", "title"),
                "location": find_col(headers, "location"),
                "apply": find_col(headers, "apply", "posting", "link"),
                "age": find_col(headers, "posted", "age", "date"),
                "visa": find_col(headers, "visa", "sponsor"),
            }
            if cols["company"] is None or cols["title"] is None or cols["apply"] is None:
                headers = None  # not a job table
            continue
        if set(line) <= set("|-: "):
            continue  # separator row
        if len(cells) < len(headers):
            continue

        url_match = HREF_RE.search(cells[cols["apply"]])
        if not url_match:
            continue  # closed listings have no apply link
        company = clean_cell(cells[cols["company"]])
        if company in ("↳", ""):
            company = jobs[-1]["company"] if jobs else ""
        raw_loc = cells[cols["location"]] if cols["location"] is not None else ""
        locations = [clean_cell(l) for l in re.split(r"</?br\s*/?>|;", raw_loc, flags=re.I)]
        posted = parse_age(cells[cols["age"]]) if cols["age"] is not None else None

        jobs.append({
            "company": company,
            "title": clean_cell(cells[cols["title"]]),
            "locations": [l for l in locations if l],
            "url": html.unescape(url_match.group(1) or url_match.group(2)),
            "date_posted": posted or NOW,
            "sponsorship": clean_cell(cells[cols["visa"]]) if cols["visa"] is not None else "",
            "source": source,
        })
    return jobs


PARSERS = {"simplify_json": parse_simplify_json, "markdown_table": parse_markdown_table}


# ---------- merge ----------

def norm(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def main():
    sources = json.loads(SOURCES_FILE.read_text())
    merged = {}
    counts = {}
    failed = []

    for src in sources:  # earlier sources win on duplicates (they have direct employer links)
        try:
            jobs = PARSERS[src["format"]](fetch(src["url"]), src["name"])
        except Exception as e:  # one broken source should not kill the run
            print(f"!! {src['name']}: {e}", file=sys.stderr)
            failed.append(src["name"])
            continue
        kept = 0
        for job in jobs:
            if not job["company"] or not job["title"] or INTERN_RE.search(job["title"]):
                continue
            if NOW - job["date_posted"] > MAX_AGE_DAYS * 86400:
                continue
            regions = regions_for(job["locations"])
            if "International" in regions and "US" not in regions:
                continue  # US jobs only
            key = (norm(job["company"]), norm(job["title"]), norm(job["locations"][0] if job["locations"] else ""))
            if key in merged:
                existing = merged[key]
                if job["source"] not in existing["sources"]:
                    existing["sources"].append(job["source"])
                existing["date_posted"] = min(existing["date_posted"], job["date_posted"])
                continue
            job["sources"] = [job.pop("source")]
            job["role"] = role_for(job["title"], job.pop("category", None))
            job["regions"] = regions
            merged[key] = job
            kept += 1
        counts[src["name"]] = {"parsed": len(jobs), "new_unique": kept}
        print(f"{src['name']}: parsed {len(jobs)}, added {kept} unique")

    if not merged:
        sys.exit("No jobs fetched from any source; leaving the existing jobs.json alone.")

    jobs = sorted(merged.values(), key=lambda j: j["date_posted"], reverse=True)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps({
        "updated": NOW,
        "sources": [{"name": s["name"], "repo": s["repo"]} for s in sources],
        "failed": failed,
        "counts": counts,
        "jobs": jobs,
    }, separators=(",", ":"), ensure_ascii=False))
    print(f"Wrote {len(jobs)} jobs to {OUTPUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
