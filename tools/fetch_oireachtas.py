#!/usr/bin/env python3
"""Find parliamentary questions (PQs) that name an ETB, using the Houses of the Oireachtas open data API.

Usage:
  python tools/fetch_oireachtas.py              # new questions since the last run (first run: the last 180 days)
  python tools/fetch_oireachtas.py --days 365   # look back further
  python tools/fetch_oireachtas.py --offline    # re-match the saved raw file (no internet)

Writes data/stats/pq.csv: date, etb, type, member, department, question (first 600 characters), url.
The API has no keyword search, so every question in the date range is read and matched here against each ETB's name
(e.g. "Longford and Westmeath ETB", "Longford Westmeath Education and Training Board", "LWETB").
Reuse is under the Oireachtas (Open Data) PSI Licence. Standard library only."""
import json, re, sys, datetime, unicodedata
from fetlib import DATA, STATS, read_csv, write_csv, http_json

API = "https://api.oireachtas.ie/v1/questions"
OUT, RAW = STATS / "pq.csv", STATS / "raw" / "pq_raw.json"
FIELDS = ["date", "etb", "type", "member", "department", "question", "url"]


def plain(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()


def patterns():
    pats = {}
    for e in read_csv(DATA / "etbs.csv"):
        places = re.sub(r"\s*ETB$", "", plain(e["name"]))
        parts = [p for p in re.split(r",\s*|\s+and\s+", places) if p]
        place = r"[\s,]*(?:and\s+|&\s*)?".join(re.escape(p).replace(r"\ ", r"\s+") for p in parts)
        alts = [place + r"\s+(?:ETB|Education\s+and\s+Training\s+Board)\b"]
        if re.fullmatch(r"[A-Z]{3,7}", e["abbr"]):
            alts.append(r"\b" + e["abbr"] + r"\b")
        # names match in any case; abbreviations only in capitals (so "Kerry etb" matches but "cmetb" in a URL does not matter)
        pats[e["id"]] = re.compile("(?i:" + alts[0] + ")" + ("|" + alts[1] if len(alts) > 1 else ""))
    return pats


def fetch(start, end):
    out, skip, limit = [], 0, 500
    while True:
        url = f"{API}?date_start={start}&date_end={end}&limit={limit}&skip={skip}&qtype=oral,written"
        j = http_json(url, timeout=120)
        res = j.get("results", [])
        out += res
        total = (j.get("head", {}).get("counts", {}) or {}).get("resultCount") or (j.get("head", {}).get("counts", {}) or {}).get("questionCount")
        print(f"  {start}..{end}: {len(out)}{'/' + str(total) if total else ''} questions read")
        skip += limit
        if not res or (total and skip >= int(total)):
            return out


def match(results, pats):
    rows = []
    for item in results:
        q = item.get("question", item)
        text = plain(q.get("showAs", ""))
        for etb, p in pats.items():
            if p.search(text):
                date, num = q.get("date", ""), q.get("questionNumber", "")
                rows.append({"date": date, "etb": etb, "type": q.get("questionType", ""),
                             "member": (q.get("by") or {}).get("showAs", ""), "department": (q.get("to") or {}).get("showAs", ""),
                             "question": text[:600], "url": f"https://www.oireachtas.ie/en/debates/question/{date}/{num}/" if num else ""})
    return rows


def main(argv):
    pats = patterns()
    old = read_csv(OUT) if OUT.exists() else []
    if "--offline" in argv:
        results = json.loads(RAW.read_text(encoding="utf-8"))
    else:
        today = datetime.date.today()
        days = int(argv[argv.index("--days") + 1]) if "--days" in argv else None
        last = max((r["date"] for r in old), default="")
        start = today - datetime.timedelta(days=days) if days else (datetime.date.fromisoformat(last) - datetime.timedelta(days=7) if last else today - datetime.timedelta(days=180))
        results, s = [], start
        while s <= today:  # month by month keeps each request small
            e = min(s + datetime.timedelta(days=30), today)
            results += fetch(s.isoformat(), e.isoformat())
            s = e + datetime.timedelta(days=1)
        RAW.parent.mkdir(parents=True, exist_ok=True)
        RAW.write_text(json.dumps(results), encoding="utf-8")
    rows = {(r["url"] or r["question"][:80], r["etb"]): r for r in old}
    new = 0
    for r in match(results, pats):
        k = (r["url"] or r["question"][:80], r["etb"])
        new += k not in rows
        rows[k] = r
    out = sorted(rows.values(), key=lambda r: (r["date"], r["etb"]), reverse=True)
    write_csv(OUT, out, FIELDS)
    print(f"{len(results)} questions read, {new} new ETB mentions, {len(out)} in data/stats/pq.csv")


if __name__ == "__main__":
    main(sys.argv[1:])
