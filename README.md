# New Grad Jobs

Collects new-grad job listings from several GitHub repos into one searchable page.

- `sources.json`: the repos to pull from. Add an entry to add a source (`simplify_json` or `markdown_table` format).
- `scripts/fetch_jobs.py`: fetches every source, drops internships and closed or old (>120 days) listings, removes duplicates, writes `docs/jobs.json`.
- `docs/`: the static site (served by GitHub Pages).
- `.github/workflows/update.yml`: reruns the script every 3 hours and commits the new `jobs.json`.

Run locally:

```sh
python3 scripts/fetch_jobs.py
python3 -m http.server -d docs   # open http://localhost:8000
```
