#!/usr/bin/env python3
"""Draft coverage candidates from the extracted text in data/fulltext/, for a researcher to review.

Usage:  python tools/draft_coverage.py
Writes data/coverage_candidates.csv: for each ETB and topic, the pages of its extracted documents where the topic's
terms appear, with a short excerpt. Nothing here is an assessment: it is a reading list. To record a finding, open the
page, read it, and add a row to data/coverage.csv (see docs/ADMIN_GUIDE.md). Pairs already in coverage.csv are skipped.

Matching uses each topic's pattern from topics.csv plus an optional stricter `text_pattern` column, because some title
patterns (e.g. "programme", "records") match almost every page of a long document. A page needs at least MIN_HITS
matches. Standard library only."""
import json, re, glob
from pathlib import Path
from fetlib import DATA, read_csv, write_csv

MIN_HITS = 2
docs = {d["id"]: d for d in read_csv(DATA / "documents.csv")}
done = {(c["etb"], c["topic"]) for c in read_csv(DATA / "coverage.csv")}
rows = []
for t in read_csv(DATA / "topics.csv"):
    pat = re.compile(t.get("text_pattern") or t["title_pattern"], re.I)
    for fp in sorted(glob.glob(str(DATA / "fulltext" / "*.json"))):
        j = json.load(open(fp, encoding="utf-8"))
        d = docs.get(j["id"])
        if not d or (d["etb"], t["topic"]) in done:
            continue
        hits = [(i + 1, len(pat.findall(p)), pat.search(p)) for i, p in enumerate(j["pages"])]
        hits = [h for h in hits if h[1] >= MIN_HITS]
        if not hits:
            continue
        hits.sort(key=lambda h: -h[1])
        best = hits[0]
        page = j["pages"][best[0] - 1]
        m = best[2]
        ex = re.sub(r"\s+", " ", page[max(0, m.start() - 100): m.end() + 140]).strip()
        rows.append({"etb": d["etb"], "topic": t["topic"], "doc_id": d["id"], "pages": ", ".join(str(h[0]) for h in sorted(hits[:6])),
                     "hits": sum(h[1] for h in hits), "excerpt": ex, "status": "under_review",
                     "method": "pattern match in extracted text; not reviewed"})
rows.sort(key=lambda r: (r["etb"], r["topic"], -r["hits"]))
write_csv(DATA / "coverage_candidates.csv", rows, ["etb", "topic", "doc_id", "pages", "hits", "excerpt", "status", "method"])
print(f"{len(rows)} candidate passages written to data/coverage_candidates.csv (review before adding anything to coverage.csv)")
