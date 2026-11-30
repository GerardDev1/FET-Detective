#!/usr/bin/env python3
"""Record what changed since the last run in data/changes.csv (shown on the site's "What's new" page).

Usage:  python tools/track_changes.py        # compare with data/history/state.json, append changes, save new state
Compares: document records (new, status, link, superseded), coverage and alignment assessments, national strategies,
indicator values and new parliamentary questions. The first run only records a baseline. Standard library only."""
import json, datetime
from fetlib import DATA, STATS, read_csv, write_csv
from indicators import compute_all

STATE = DATA / "history" / "state.json"
CHANGES = DATA / "changes.csv"
FIELDS = ["date", "kind", "etb", "item", "change", "ref"]


def current():
    s = {"docs": {}, "coverage": {}, "alignment": {}, "national": {}, "indicators": {}, "pq": {}}
    for d in read_csv(DATA / "documents.csv"):
        s["docs"][d["id"]] = {"etb": d["etb"], "title": d["title"], "status": d["status"], "url": d["url"], "superseded_by": d["superseded_by"]}
    for c in read_csv(DATA / "coverage.csv"):
        s["coverage"][f"{c['etb']}|{c['topic']}"] = {"etb": c["etb"], "status": c["status"], "doc": c["doc_id"]}
    for a in read_csv(DATA / "alignment.csv"):
        s["alignment"][f"{a['etb']}|{a['pillar']}|{a['doc_id']}"] = {"etb": a["etb"], "status": a["status"]}
    for n in read_csv(DATA / "national.csv"):
        s["national"][n["title"]] = {"status": n["status"], "url": n["url"]}
    try:
        inds, values, metas, _ = compute_all()
        for iid, vals in values.items():
            for etb, v in vals.items():
                s["indicators"][f"{iid}|{etb}"] = {"etb": etb, "value": v, "time": metas[iid]["time"]}
    except FileNotFoundError:
        pass
    if (STATS / "pq.csv").exists():
        for q in read_csv(STATS / "pq.csv"):
            s["pq"][f"{q['url']}|{q['etb']}"] = {"etb": q["etb"], "date": q["date"], "q": q["question"][:140], "url": q["url"]}
    return s


def diff(old, new, today):
    out = []
    add = lambda kind, etb, item, change, ref="": out.append({"date": today, "kind": kind, "etb": etb, "item": item, "change": change, "ref": ref})
    for k, d in new["docs"].items():
        o = old["docs"].get(k)
        if not o:
            add("document", d["etb"], d["title"], "New record", k)
            continue
        if o["status"] != d["status"]:
            add("document", d["etb"], d["title"], f"Status {o['status']} → {d['status']}", k)
        if o["url"] != d["url"]:
            add("document", d["etb"], d["title"], "Link changed", k)
        if d["superseded_by"] and not o["superseded_by"]:
            add("document", d["etb"], d["title"], "Marked as superseded", k)
    for k in old["docs"].keys() - new["docs"].keys():
        add("document", old["docs"][k]["etb"], old["docs"][k]["title"], "Record removed", k)
    for part, kind in (("coverage", "coverage"), ("alignment", "alignment")):
        for k, d in new[part].items():
            o = old[part].get(k)
            if not o or o["status"] != d["status"]:
                add(kind, d["etb"], k.split("|", 1)[1].replace("|", " · "), f"{o['status'] + ' → ' if o else 'New: '}{d['status']}")
    for k, d in new["national"].items():
        o = old["national"].get(k)
        if not o or o["status"] != d["status"]:
            add("national", "", k, f"{o['status'] + ' → ' if o else 'New: '}{d['status']}")
    for k, d in new["indicators"].items():
        o = old["indicators"].get(k)
        if o and (o["value"] != d["value"] or o["time"] != d["time"]):
            add("data", d["etb"], k.split("|")[0], f"{o['value']:g} ({o['time']}) → {d['value']:g} ({d['time']})")
        elif not o and old["indicators"]:
            add("data", d["etb"], k.split("|")[0], f"First value: {d['value']:g} ({d['time']})")
    if old["indicators"] == {} and new["indicators"]:
        add("data", "", "Official statistics", f"First load: {len({k.split('|')[0] for k in new['indicators']})} indicators")
    for k, d in new["pq"].items():
        if k not in old["pq"] and old["pq"]:
            add("oireachtas", d["etb"], d["q"], f"Parliamentary question {d['date']}", d["url"])
    if old["pq"] == {} and new["pq"]:
        add("oireachtas", "", "Parliamentary questions", f"First load: {len(new['pq'])} questions naming an ETB")
    return out


def main():
    today = datetime.date.today().isoformat()
    new = current()
    if not STATE.exists():
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(new, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        rows = read_csv(CHANGES) if CHANGES.exists() else []
        rows.insert(0, {"date": today, "kind": "baseline", "etb": "", "item": "Change tracking started", "change": f"{len(new['docs'])} documents recorded", "ref": ""})
        write_csv(CHANGES, rows, FIELDS)
        print("Baseline recorded. Changes are listed from the next run.")
        return
    old = json.loads(STATE.read_text(encoding="utf-8"))
    for k in new:
        old.setdefault(k, {})
    ch = diff(old, new, today)
    rows = ch + (read_csv(CHANGES) if CHANGES.exists() else [])
    write_csv(CHANGES, rows[:2000], FIELDS)
    STATE.write_text(json.dumps(new, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(f"{len(ch)} changes recorded in data/changes.csv")


if __name__ == "__main__":
    main()
