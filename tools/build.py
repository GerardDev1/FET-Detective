#!/usr/bin/env python3
"""Validate the CSV files in data/ and generate assets/js/data.js.

Usage:   python tools/build.py            # validate + generate
         python tools/build.py --check    # validate only
         python tools/build.py --stats    # also print a summary by ETB
Standard library only (Python 3.8+). Exits with status 1 if any error is found."""
import csv, json, re, sys, datetime, glob
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOC_STATUS = {"located", "verified", "under_review", "outdated"}
COV_STATUS = {"verified_coverage", "located", "under_review", "not_located", "outdated", "not_assessed"}
NAT_STATUS = {"located", "verified", "under_review", "outdated", "not_assessed"}
DOC_TYPES = {"policy", "webpage", "strategy", "service_plan", "annual_report", "financial_statements",
             "performance_agreement", "qqi_report", "report", "procedure", "guideline"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
errors, warnings = [], []

def read(name):
    with open(DATA / name, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def err(msg): errors.append(msg)
def warn(msg): warnings.append(msg)

def check_date(row_id, field, value):
    if value and not DATE.match(value):
        err(f"{row_id}: {field} '{value}' must be YYYY-MM-DD")

etbs = read("etbs.csv")
etb_ids = {e["id"] for e in etbs}
if len(etb_ids) != len(etbs): err("etbs.csv: duplicate id")
fields = read("fields.csv")
field_names = {f["field"] for f in fields}
topics = read("topics.csv")
topic_names = {t["topic"] for t in topics}
for t in topics:
    try: re.compile(t["title_pattern"])
    except re.error as e: err(f"topics.csv: bad pattern for '{t['topic']}': {e}")

docs = read("documents.csv")
doc_ids = set()
for i, d in enumerate(docs, start=2):
    rid = d["id"] or f"documents.csv line {i}"
    if not d["id"]: err(f"{rid}: missing id")
    elif d["id"] in doc_ids: err(f"{rid}: duplicate id")
    doc_ids.add(d["id"])
    for req in ("etb", "title", "doc_type", "url", "status", "checked"):
        if not d[req]: err(f"{rid}: missing {req}")
    if d["etb"] and d["etb"] not in etb_ids: err(f"{rid}: unknown etb '{d['etb']}'")
    if d["url"] and not d["url"].startswith(("http://", "https://")): err(f"{rid}: url must start with http(s)://")
    if d["status"] not in DOC_STATUS: err(f"{rid}: status '{d['status']}' not in {sorted(DOC_STATUS)}")
    if d["doc_type"] and d["doc_type"] not in DOC_TYPES: warn(f"{rid}: unusual doc_type '{d['doc_type']}'")
    for f in ("published", "checked", "reviewed_at", "review_due", "last_link_check"): check_date(rid, f, d[f])
    if d["status"] == "verified":
        for req in ("reviewed_at", "reviewer", "evidence_notes"):
            if not d[req]: err(f"{rid}: verified records need {req}")
        if d["content_reviewed"] != "yes": err(f"{rid}: verified records need content_reviewed=yes")
for d in docs:
    if d["superseded_by"] and d["superseded_by"] not in doc_ids: err(f"{d['id']}: superseded_by '{d['superseded_by']}' not found")
seen = {}
for d in docs:
    k = (d["etb"], d["url"])
    if k in seen and d["title"] == seen[k]: warn(f"{d['id']}: duplicate of an earlier record (same ETB, URL and title)")
    seen[k] = d["title"]

ft = {}
for fp in sorted(glob.glob(str(DATA / "fulltext" / "*.json"))):
    j = json.load(open(fp, encoding="utf-8"))
    if j["id"] not in doc_ids: err(f"fulltext/{Path(fp).name}: no record with id '{j['id']}'")
    else: ft[j["id"]] = j["pages"]

facts = read("facts.csv")
for f in facts:
    if f["etb"] not in etb_ids: err(f"facts.csv: unknown etb '{f['etb']}'")
    if f["field"] not in field_names: err(f"facts.csv: unknown field '{f['field']}'")
    check_date(f"facts {f['etb']}/{f['field']}", "checked", f["checked"])

coverage = read("coverage.csv")
for c in coverage:
    cid = f"coverage {c['etb']}/{c['topic']}"
    if c["etb"] not in etb_ids: err(f"{cid}: unknown etb")
    if c["topic"] not in topic_names: err(f"{cid}: topic not in topics.csv")
    if c["status"] not in COV_STATUS: err(f"{cid}: status '{c['status']}' not in {sorted(COV_STATUS)}")
    if c["doc_id"] and c["doc_id"] not in doc_ids: err(f"{cid}: doc_id '{c['doc_id']}' not found")
    check_date(cid, "reviewed_at", c["reviewed_at"])
    if c["status"] == "verified_coverage":
        for req in ("doc_id", "evidence", "reviewed_at", "assessor"):
            if not c[req]: err(f"{cid}: verified_coverage needs {req}")

national = read("national.csv")
for n in national:
    if n["status"] not in NAT_STATUS: err(f"national.csv: '{n['title']}' has bad status '{n['status']}'")
    if n.get("phase", "current") not in ("current", "previous", "in_development"): err(f"national.csv: '{n['title']}' phase must be current, previous or in_development")
    for k in ("url", "doc_url"):
        if n.get(k) and not n[k].startswith("https://"): err(f"national.csv: '{n['title']}' {k} must start with https://")
    check_date(f"national.csv '{n['title']}'", "checked", n.get("checked", ""))
synonyms = {}
for s in read("synonyms.csv"):
    term, rel = list(s.values())[0], list(s.values())[1]
    synonyms[term.strip().lower()] = [x.strip().lower() for x in rel.split(";") if x.strip()]

# ---- strategic layer: pillars, geography, alignment, equality figures, statistics ----
def opt(name):
    return read(name) if (DATA / name).exists() else []
pillars = opt("pillars.csv")
pillar_ids = {p["id"] for p in pillars}
for t in topics:
    if t.get("pillar") and t["pillar"] not in pillar_ids: err(f"topics.csv: '{t['topic']}' has unknown pillar '{t['pillar']}'")
    if t.get("text_pattern"):
        try: re.compile(t["text_pattern"])
        except re.error as e: err(f"topics.csv: bad text_pattern for '{t['topic']}': {e}")
for g in opt("geo.csv"):
    if g["etb"] and g["etb"] not in etb_ids | {"_state"}: err(f"geo.csv: unknown etb '{g['etb']}' for {g['label']}")
alignment = opt("alignment.csv")
for a in alignment:
    aid = f"alignment {a['etb']}/{a['pillar']}"
    if a["etb"] not in etb_ids: err(f"{aid}: unknown etb")
    if a["pillar"] not in pillar_ids: err(f"{aid}: unknown pillar")
    if a["status"] not in COV_STATUS: err(f"{aid}: status '{a['status']}' not in {sorted(COV_STATUS)}")
    if a["doc_id"] and a["doc_id"] not in doc_ids: err(f"{aid}: doc_id '{a['doc_id']}' not found")
    check_date(aid, "reviewed_at", a["reviewed_at"])
    if a["status"] == "verified_coverage":
        for req in ("doc_id", "commitment", "page", "reviewed_at", "assessor"):
            if not a[req]: err(f"{aid}: verified_coverage needs {req}")
equality = opt("equality.csv")
for q in equality:
    qid = f"equality {q['etb']}/{q['measure']}"
    if q["etb"] not in etb_ids: err(f"{qid}: unknown etb")
    if not re.match(r"^\d+(\.\d+)?$", q["value"]): err(f"{qid}: value '{q['value']}' must be a number")
    if not q["source_url"].startswith("http"): err(f"{qid}: needs a source_url")
    check_date(qid, "checked", q["checked"])
for s in opt("sources.csv"):
    if s["type"] not in ("pxstat", "csv"): err(f"sources.csv: {s['id']} type must be pxstat or csv")
    if s["enabled"] not in ("yes", "no"): err(f"sources.csv: {s['id']} enabled must be yes or no")
research = opt("research.csv")
for r in research:
    rid = f"research {r['id']}"
    if not r["url"].startswith("https://"): err(f"{rid}: url must start with https://")
    if r["etb"] and r["etb"] not in etb_ids: err(f"{rid}: unknown etb '{r['etb']}'")
    if r["pillar"] and r["pillar"] not in pillar_ids: err(f"{rid}: unknown pillar '{r['pillar']}'")
    if r["year"] and not re.match(r"^\d{4}$", r["year"]): err(f"{rid}: year must be four digits or blank")
    check_date(rid, "checked", r["checked"])
if len({r["id"] for r in research}) != len(research): err("research.csv: ids must be unique")
learner_voice = opt("learner_voice.csv")
for v in learner_voice:
    vid = f"learner_voice {v['etb']}"
    if v["etb"] not in etb_ids: err(f"{vid}: unknown etb")
    if v["status"] not in COV_STATUS: err(f"{vid}: status '{v['status']}' not in {sorted(COV_STATUS)}")
    for k in ("source_url", "etb_report_url"):
        if v[k] and not v[k].startswith("https://"): err(f"{vid}: {k} must start with https://")
    check_date(vid, "checked", v["checked"])
timeline = opt("timeline.csv")
for t in timeline:
    tid = f"timeline {t['etb']}/{t['title']}"
    if t["etb"] not in etb_ids | {"_national"}: err(f"{tid}: unknown etb")
    if t["kind"] not in ("strategy", "national", "spa", "spa_expected", "qqi"): err(f"{tid}: kind must be strategy, national, spa, spa_expected or qqi")
    if not (re.match(r"^\d{4}$", t["start"]) and re.match(r"^\d{4}$", t["end"]) and t["start"] <= t["end"]): err(f"{tid}: start and end must be years, start first")
    if t["url"] and not t["url"].startswith("https://"): err(f"{tid}: url must start with https://")
    check_date(tid, "checked", t["checked"])
ind_rows = opt("indicators.csv")
ind_ids = {i["id"] for i in ind_rows}
for i in ind_rows:
    if i["section"] not in ("context", "provision", "outcomes"): err(f"indicators.csv: {i['id']} section must be context, provision or outcomes")
    if i["enabled"] not in ("yes", "no"): err(f"indicators.csv: {i['id']} enabled must be yes or no")
    if i["pillar"] and i["pillar"] not in pillar_ids: err(f"indicators.csv: {i['id']} unknown pillar")
    if i["source"].startswith("ratio:") and not set(i["source"][6:].split("/")) <= ind_ids: err(f"indicators.csv: {i['id']} ratio refers to unknown indicators")

stats_out = {"indicators": [], "problems": {}, "catalogue": [], "fetched": ""}
if ind_rows and not errors:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from indicators import compute_all
    _, ind_values, ind_meta, ind_problems = compute_all()
    for i in ind_rows:
        stats_out["indicators"].append({**{k: i[k] for k in ("id", "label", "section", "pillar", "unit", "note", "enabled")},
                                        "meta": ind_meta.get(i["id"]), "values": ind_values.get(i["id"], {})})
    stats_out["problems"] = ind_problems
    for iid, why in ind_problems.items(): print(f"note: indicator '{iid}' has no values yet: {why}")
STATS_DIR = DATA / "stats"
if (STATS_DIR / "catalogue.csv").exists():
    stats_out["catalogue"] = [{k: c[k] for k in ("id", "type", "label", "updated", "fetched", "geo_type", "status", "message", "source_url", "rows")} for c in read("stats/catalogue.csv")]
    stats_out["fetched"] = max([c["fetched"] for c in stats_out["catalogue"] if c["fetched"]], default="")
pq_all = read("stats/pq.csv") if (STATS_DIR / "pq.csv").exists() else []
pq = {"count": {}, "latest": {}, "from": min([q["date"] for q in pq_all], default=""), "to": max([q["date"] for q in pq_all], default="")}
for q in pq_all:  # pq.csv is sorted newest first
    pq["count"][q["etb"]] = pq["count"].get(q["etb"], 0) + 1
    if len(pq["latest"].setdefault(q["etb"], [])) < 8: pq["latest"][q["etb"]].append(q)
changes = opt("changes.csv")[:150]
candidates = opt("coverage_candidates.csv")

for w in warnings: print("warning:", w)
for e in errors: print("ERROR:", e)
print(f"{len(ft)} documents with extracted text,",end=" ")
print(f"{len(docs)} documents, {len(facts)} facts, {len(coverage)} coverage assessments, {len(errors)} errors, {len(warnings)} warnings")
if errors: sys.exit(1)

if "--stats" in sys.argv:
    for e in etbs:
        mine = [d for d in docs if d["etb"] == e["id"]]
        print(f"  {e['abbr']:<20}{len(mine):>4} records, {sum(d['status']=='verified' for d in mine)} verified")
if "--check" in sys.argv: sys.exit(0)

fd = {
    "meta": {"built": max([d["checked"] for d in docs] + [f["checked"] for f in facts]), "contact": ""},  # latest research date, so rebuilds are reproducible
    "etbs": [{"id": e["id"], "name": e["name"], "abbr": e["abbr"], "area": e["area"], "itemised": e["policy_list_itemised"] == "yes"} for e in etbs],
    "fields": [{"field": f["field"], "section": f["section"]} for f in sorted(fields, key=lambda x: int(x["order"]))],
    "facts": {},
    "docs": [{**{k: d[k] for k in d}, "fulltext": d["id"] in ft} for d in docs],
    "coverage": coverage,
    "national": national,
    "topics": [{"category": t["category"], "topic": t["topic"], "pattern": t["title_pattern"], "pillar": t.get("pillar", "")} for t in topics],
    "synonyms": synonyms,
    "pillars": pillars,
    "alignment": alignment,
    "equality": equality,
    "stats": stats_out,
    "pq": pq,
    "changes": changes,
    "candidates": candidates,
    "research": research,
    "learner_voice": learner_voice,
    "timeline": timeline,
}
for f in facts: fd["facts"].setdefault(f["etb"], {})[f["field"]] = {"html": f["html"], "checked": f["checked"], "source": f["source_url"]}
out = ROOT / "assets" / "js" / "data.js"
out.write_text("/* GENERATED by tools/build.py from data/*.csv. Do not edit by hand. */\nwindow.FD=" + json.dumps(fd, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print("wrote", out.relative_to(ROOT))
(ROOT / "assets" / "js" / "fulltext.js").write_text("/* GENERATED by tools/build.py from data/fulltext/*.json. Loaded on demand by the search. */\nwindow.FT=" + json.dumps(ft, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print("wrote assets/js/fulltext.js")

# ---- statistics explorer: every fetched table, compactly, loaded only when the Data explorer opens ----
explorer = []
if (STATS_DIR / "catalogue.csv").exists():
    for c in read("stats/catalogue.csv"):
        f = STATS_DIR / f"{c['id']}.csv"
        if c["status"] != "ok" or not f.exists():
            continue
        rows = read(f"stats/{c['id']}.csv")
        if not rows:
            continue
        dims = [k for k in rows[0] if k not in ("Value", "Unit", "ETB") and not (k == "Geography" and not any(r["Geography"] for r in rows))]
        cats = {d: [] for d in dims}
        idx = {d: {} for d in dims}
        enc = []
        for r in rows:
            try:
                val = float(r["Value"])
            except ValueError:
                continue
            code = []
            for d in dims:
                v = r[d]
                if v not in idx[d]:
                    idx[d][v] = len(cats[d])
                    cats[d].append(v)
                code.append(idx[d][v])
            enc.append(code + [round(val, 4), r.get("ETB", "")])
        explorer.append({"id": c["id"], "label": c["label"], "source_url": c["source_url"], "updated": (c["updated"] or "")[:10],
                         "geo": c["geo_type"], "unit": rows[0].get("Unit", ""), "dims": dims, "cats": [cats[d] for d in dims], "rows": enc})
(ROOT / "assets" / "js" / "stats.js").write_text("/* GENERATED by tools/build.py from data/stats/*.csv. Loaded on demand by the Data explorer. */\nwindow.FS=" + json.dumps(explorer, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print("wrote assets/js/stats.js")
