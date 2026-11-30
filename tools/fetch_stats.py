#!/usr/bin/env python3
"""Fetch official statistics listed in data/sources.csv and save tidy CSVs in data/stats/, ready for tools/build.py.

Usage:
  python tools/fetch_stats.py                      # fetch every enabled source
  python tools/fetch_stats.py SOL02 FEO14          # fetch only these
  python tools/fetch_stats.py --offline            # re-process the raw files already downloaded (no internet)
  python tools/fetch_stats.py --discover "further education, solas, highest level of education"
                                                   # search CSO PxStat and data.gov.ie; writes data/stats/discover.csv
  python tools/fetch_stats.py --show SOL02         # print a table's dimensions and categories (after fetching)

Sources
  pxstat  CSO PxStat table code (e.g. SOL02). Read as JSON-stat 2.0 from ws.cso.ie.
  csv     Any open CSV URL (e.g. Pobal HP Deprivation Index). Options in the `options` column: geo_col=COUNTY;...

What it writes
  data/stats/<ID>.csv       one row per cell: Statistic, Time, Geography, ETB, other dimensions..., Value, Unit
                            (csv sources keep their own columns plus ETB)
  data/stats/catalogue.csv  what was fetched, when, whether it has an ETB or county breakdown, and its dimensions
  data/stats/raw/           the downloaded files (not committed; see .gitignore)

ETB column: filled when the table has an ETB dimension (labels like "Longford and Westmeath ETB") or a county
dimension (mapped with data/geo.csv). "Dublin" as a whole is never assigned (it spans CDETB and DDLETB). The state
total is marked _state. Standard library only."""
import json, re, sys, datetime, urllib.parse
from fetlib import ROOT, DATA, STATS, Geo, read_csv, write_csv, http_get, http_json, norm

PX = "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API."
RAW = STATS / "raw"
NOW = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
geo = Geo()


# ---------- JSON-stat 2.0 ----------
def flatten_jsonstat(js):
    """Return (rows, meta). rows: list of dicts keyed by dimension label, plus 'Value' and 'Unit'."""
    if js.get("class") != "dataset" and "dataset" in js:
        js = js["dataset"]
    ids, sizes, dims = js["id"], js["size"], js["dimension"]
    role = js.get("role", {})
    cats = []
    for d in ids:
        c = dims[d]["category"]
        idx = c.get("index")
        if idx is None:
            order = list(c["label"].keys())
        elif isinstance(idx, list):
            order = idx
        else:
            order = sorted(idx, key=lambda k: idx[k])
        lab = c.get("label", {})
        cats.append([(k, lab.get(k, k)) for k in order])
    time_d = (role.get("time") or [None])[0] or next((d for d in ids if re.search(r"tlist|year|quarter|month", d, re.I)), None)
    stat_d = (role.get("metric") or [None])[0] or next((d for d in ids if d.upper() == "STATISTIC"), None)
    units = dims[stat_d]["category"].get("unit", {}) if stat_d else {}
    vals = js["value"]
    total = 1
    for s in sizes:
        total *= s
    get = (lambda i: vals.get(str(i))) if isinstance(vals, dict) else (lambda i: vals[i] if i < len(vals) else None)
    labels = {d: dims[d].get("label", d) for d in ids}
    rows = []
    for i in range(total):
        v = get(i)
        if v is None:
            continue
        rem, combo = i, []
        for s in reversed(sizes):
            combo.append(rem % s)
            rem //= s
        combo.reverse()
        r = {}
        for d, k, c in zip(ids, combo, cats):
            r[d] = c[k][1]
            if d == stat_d:
                u = units.get(c[k][0], {})
                r["Unit"] = u.get("label", "") if isinstance(u, dict) else str(u)
        r["Value"] = v
        rows.append(r)
    meta = {"label": js.get("label", ""), "updated": js.get("updated", ""), "ids": ids, "labels": labels,
            "time": time_d, "stat": stat_d, "role_geo": (role.get("geo") or [None])[0],
            "cats": {d: [c[1] for c in cs] for d, cs in zip(ids, cats)}}
    return rows, meta


def tidy_pxstat(code, js):
    rows, m = flatten_jsonstat(js)
    # find the geography: ETB names or counties, in any non-time, non-statistic dimension
    geo_d, geo_type, gmap = None, None, {}
    cand = [m["role_geo"]] + [d for d in m["ids"] if d not in (m["role_geo"], m["time"], m["stat"])]
    for d in [x for x in cand if x]:
        t, mp = geo.classify(m["cats"][d])
        if t:
            geo_d, geo_type, gmap = d, t, mp
            break
    other = [d for d in m["ids"] if d not in (geo_d, m["time"], m["stat"])]
    out = []
    for r in rows:
        o = {"Statistic": r.get(m["stat"], ""), "Time": r.get(m["time"], ""),
             "Geography": r.get(geo_d, "") if geo_d else "", "ETB": gmap.get(r.get(geo_d), "") if geo_d else ""}
        for d in other:
            o[m["labels"][d]] = r[d]
        o["Value"], o["Unit"] = r["Value"], r.get("Unit", "")
        out.append(o)
    if len(out) > 200000 and geo_d:
        out = [o for o in out if o["ETB"]]
    fields = ["Statistic", "Time", "Geography", "ETB"] + [m["labels"][d] for d in other] + ["Value", "Unit"]
    dims = {m["labels"][d]: m["cats"][d][:60] for d in m["ids"]}
    cat = {"id": code, "type": "pxstat", "label": m["label"], "updated": m["updated"], "geo_type": geo_type or "",
           "geo_dim": m["labels"].get(geo_d, "") if geo_d else "", "time_dim": m["labels"].get(m["time"], ""),
           "stat_dim": m["labels"].get(m["stat"], ""), "rows": len(out), "dimensions": json.dumps(dims, ensure_ascii=False),
           "source_url": f"https://data.cso.ie/table/{code}"}
    return out, fields, cat


# ---------- generic CSV ----------
def tidy_csv(sid, text, opts):
    import csv, io
    rows = list(csv.DictReader(io.StringIO(text)))
    cols = list(rows[0].keys()) if rows else []
    gcol = opts.get("geo_col")
    if not gcol:  # the column whose values look most like counties
        best = 0
        for c in cols:
            vals = {r[c] for r in rows[:5000]}
            n = len({geo.unit_of(v)[0] for v in vals if geo.unit_of(v) and geo.unit_of(v)[0] not in ("", "_state")})
            if n > best:
                best, gcol = n, c
        if best < 10:
            gcol = None
    for r in rows:
        u = geo.unit_of(r.get(gcol, "")) if gcol else None
        r["ETB"] = u[0] if u else ""
    cat = {"id": sid, "type": "csv", "label": opts.get("label", sid), "updated": "", "geo_type": "county" if gcol else "",
           "geo_dim": gcol or "", "time_dim": "", "stat_dim": "", "rows": len(rows),
           "dimensions": json.dumps({"columns": cols}, ensure_ascii=False), "source_url": opts.get("url", "")}
    return rows, cols + ["ETB"], cat


# ---------- discovery ----------
def discover(terms):
    terms = [t.strip().lower() for t in terms.split(",") if t.strip()]
    found = []
    try:
        col = http_json(PX + "ReadCollection/en", timeout=300)
        items = (col.get("link") or col.get("data", {}).get("link") or {}).get("item", [])
        for it in items:
            lab = it.get("label", "")
            code = (it.get("extension") or {}).get("matrix") or (re.search(r"ReadDataset/([A-Za-z0-9]+)/", it.get("href", "")) or [None, ""])[1]
            if any(t in lab.lower() or t == code.lower() for t in terms):
                found.append({"source": "CSO PxStat", "code": code, "label": lab, "updated": it.get("updated", ""),
                              "url": f"https://data.cso.ie/table/{code}"})
        print(f"PxStat: {len(items)} tables searched")
    except Exception as e:
        print("PxStat search failed:", e)
    for t in terms:
        try:
            res = http_json("https://data.gov.ie/api/3/action/package_search?rows=100&q=" + urllib.parse.quote(t))["result"]["results"]
            for p in res:
                urls = [r.get("url", "") for r in p.get("resources", [])]
                code = next((m.group(1) for u in urls for m in [re.search(r"ReadDataset/([A-Za-z0-9]+)/", u)] if m), "")
                found.append({"source": "data.gov.ie (" + ((p.get("organization") or {}).get("title") or "") + ")", "code": code,
                              "label": p.get("title", ""), "updated": p.get("metadata_modified", "")[:10],
                              "url": "https://data.gov.ie/dataset/" + p.get("name", "")})
        except Exception as e:
            print(f"data.gov.ie search for '{t}' failed:", e)
    seen, out = set(), []
    for f in found:
        k = (f["code"] or f["url"])
        if k not in seen:
            seen.add(k); out.append(f)
    write_csv(STATS / "discover.csv", out, ["source", "code", "label", "updated", "url"])
    print(f"{len(out)} candidate tables written to data/stats/discover.csv. Add the useful codes to data/sources.csv.")


def show(code):
    cat = {c["id"]: c for c in read_csv(STATS / "catalogue.csv")}.get(code)
    if not cat:
        sys.exit(f"{code} is not in data/stats/catalogue.csv yet. Fetch it first.")
    print(f"{code}: {cat['label']} (updated {cat['updated']}) · geography: {cat['geo_type'] or 'none found'} {cat['geo_dim']}")
    for d, cs in json.loads(cat["dimensions"]).items():
        print(f"  {d}: " + " | ".join(cs[:25]) + (" …" if len(cs) > 25 else ""))


def main(argv):
    if "--discover" in argv:
        return discover(argv[argv.index("--discover") + 1])
    if "--show" in argv:
        return show(argv[argv.index("--show") + 1])
    offline = "--offline" in argv
    only = {a.upper() for a in argv if not a.startswith("--")}
    sources = [s for s in read_csv(DATA / "sources.csv") if s["enabled"] == "yes" and (not only or s["id"].upper() in only)]
    old = {c["id"]: c for c in read_csv(STATS / "catalogue.csv")} if (STATS / "catalogue.csv").exists() else {}
    RAW.mkdir(parents=True, exist_ok=True)
    ok = fail = 0
    for s in sources:
        sid, opts = s["id"], dict(kv.split("=", 1) for kv in s.get("options", "").split(";") if "=" in kv)
        opts.setdefault("label", s["label"]); opts.setdefault("url", s["url"])
        raw = RAW / (sid + (".json" if s["type"] == "pxstat" else ".csv"))
        try:
            if not offline:
                url = PX + f"ReadDataset/{sid}/JSON-stat/2.0/en" if s["type"] == "pxstat" else s["url"]
                raw.write_bytes(http_get(url, timeout=300))
            if not raw.exists():
                raise FileNotFoundError(f"no raw file {raw.name}; run without --offline first")
            if s["type"] == "pxstat":
                rows, fields, cat = tidy_pxstat(sid, json.loads(raw.read_bytes().decode("utf-8-sig")))
            else:
                text = raw.read_bytes().decode("utf-8-sig", errors="replace")
                rows, fields, cat = tidy_csv(sid, text, opts)
            write_csv(STATS / f"{sid}.csv", rows, fields)
            cat.update(fetched=NOW if not offline else old.get(sid, {}).get("fetched", ""), status="ok", message="")
            old[sid] = cat
            mapped = len({r["ETB"] for r in rows if r.get("ETB") and r["ETB"] != "_state"})
            print(f"ok    {sid:<14} {cat['rows']:>7} rows · {cat['geo_type'] or 'no ETB/county breakdown'}{f' ({mapped} ETBs)' if mapped else ''} · {cat['label'][:60]}")
            ok += 1
        except Exception as e:
            prev = old.get(sid, {"id": sid, "type": s["type"], "label": s["label"]})
            prev.update(status="error", message=str(e)[:200])
            old[sid] = prev
            print(f"FAIL  {sid:<14} {e}")
            fail += 1
    fields = ["id", "type", "label", "updated", "fetched", "geo_type", "geo_dim", "time_dim", "stat_dim", "rows", "status", "message", "source_url", "dimensions"]
    write_csv(STATS / "catalogue.csv", sorted(old.values(), key=lambda c: c["id"]), fields)
    print(f"{ok} fetched, {fail} failed. Next: python tools/build.py")
    if sources and not ok:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
