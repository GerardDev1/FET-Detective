"""Turn the tidy tables in data/stats/ into one value per ETB for each indicator in data/indicators.csv.

Indicator columns
  source     a table id (SOL02), a pattern (SOL* = the first SOL table that resolves), or ratio:<num_id>/<den_id>
  statistic  regex matched against the Statistic column (pxstat) or, for csv sources, a column name or
             auto:pop / auto:score
  filters    Dimension=Category;Dimension=Category   (anything not filtered is set to its total, e.g. "Both sexes")
             Dimension=A|B adds up several categories (counts only)
  agg        sum (add up counties into ETBs), value (one row per ETB), wmean:<weight column or auto:pop>, per:1000
Values are only produced when every choice is unambiguous; otherwise the reason is reported and the indicator is
shown on the site as awaiting configuration. Nothing is estimated."""
import fnmatch, json, re
from fetlib import DATA, STATS, read_csv

BASE = {"Statistic", "Time", "Geography", "ETB", "Value", "Unit"}
TOTAL = re.compile(r"^(all|total|both sexes|state|ireland|all (ages|persons|levels|programmes|ages|nationalities|.*))$|^all\b|\btotal\b", re.I)


def _num(v):
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def _resolve_px(ind, tid, cat):
    rows = read_csv(STATS / f"{tid}.csv")
    if not rows:
        return None, f"{tid}: empty"
    stats = sorted({r["Statistic"] for r in rows})
    if ind["statistic"]:
        stats = [s for s in stats if re.search(ind["statistic"], s, re.I)]
    if not stats:
        return None, f"{tid}: no statistic matches '{ind['statistic']}'"
    if len(stats) > 1:
        return None, f"{tid}: statistic '{ind['statistic']}' is ambiguous: {stats[:5]}"
    rows = [r for r in rows if r["Statistic"] == stats[0]]
    filt = dict(kv.split("=", 1) for kv in ind["filters"].split(";") if "=" in kv)
    for d, v in filt.items():
        if d not in rows[0]:
            return None, f"{tid}: no dimension '{d}'"
        want = {x.strip().lower() for x in v.split("|")}  # 'A|B' = add up categories A and B
        rows = [r for r in rows if r[d].strip().lower() in want]
    for d in [k for k in rows[0] if k not in BASE and k not in filt] if rows else []:
        vals = sorted({r[d] for r in rows})
        if len(vals) > 1:
            tot = [v for v in vals if TOTAL.search(v)]
            if len(tot) != 1:
                return None, f"{tid}: set a filter for '{d}' (e.g. {d}={vals[0]})"
            rows = [r for r in rows if r[d] == tot[0]]
    if not rows:
        return None, f"{tid}: no rows left after filters"
    times = sorted({r["Time"] for r in rows if r["ETB"]})
    if not times:
        return None, f"{tid}: no ETB or county rows"
    unit = rows[0]["Unit"]
    series = {}
    for t in times:  # every year, so the site can filter by year; the latest is the headline value
        out = {}
        for r in rows:
            if r["Time"] != t or not r["ETB"]:
                continue
            v = _num(r["Value"])
            if v is None:
                continue
            o = out.setdefault(r["ETB"], {"value": 0.0, "n": 0})
            o["value"] += v
            o["n"] += 1
        if cat["geo_type"] == "county" and re.search(r"%|per|rate|average|mean|median|index", unit + " " + stats[0], re.I):
            if any(o["n"] > 1 for e, o in out.items() if e != "_state"):
                return None, f"{tid}: '{stats[0]}' ({unit}) is a rate; it cannot be added across counties"
        if cat["geo_type"] == "etb" and any(o["n"] > 1 for o in out.values()):
            return None, f"{tid}: more than one row per ETB; add filters"
        series[t] = out
    t = times[-1]
    meta = {"table": tid, "time": t, "statistic": stats[0], "unit": unit or ind["unit"], "source_url": cat.get("source_url", ""),
            "geo": cat["geo_type"], "label": cat.get("label", ""),
            "series": {y: {e: round(o["value"], 4) for e, o in s.items()} for y, s in series.items()}}
    return ({e: {"value": o["value"], "n": o["n"]} for e, o in series[t].items()}, meta), None


def _pick_col(cols, spec):
    if not spec.startswith("auto:"):
        return spec if spec in cols else None
    kind = spec[5:]
    if kind == "pop":
        c = [x for x in cols if re.search(r"pop", x, re.I)]
        c.sort(key=lambda x: (not re.search(r"22", x), not re.search(r"tot", x, re.I), len(x)))
    else:
        c = [x for x in cols if re.search(r"rel|score|index", x, re.I) and not re.search(r"pop|abs|cat|class|label|desc", x, re.I)]
        c.sort(key=lambda x: (not re.search(r"22", x), not re.search(r"rel", x, re.I), len(x)))
    return c[0] if c else None


def _resolve_csv(ind, tid, cat):
    rows = read_csv(STATS / f"{tid}.csv")
    if not rows:
        return None, f"{tid}: empty"
    cols = list(rows[0].keys())
    col = _pick_col(cols, ind["statistic"])
    if not col:
        return None, f"{tid}: no column for '{ind['statistic']}' (columns: {cols[:12]})"
    agg = ind["agg"]
    wcol = _pick_col(cols, agg.split(":", 1)[1]) if agg.startswith("wmean:") else None
    if agg.startswith("wmean:") and not wcol:
        return None, f"{tid}: no weight column for '{agg}'"
    acc = {}
    for r in rows:
        v = _num(r[col])
        if v is None:
            continue
        w = _num(r[wcol]) if wcol else 1.0
        if w is None:
            continue
        for e in ([r["ETB"]] if r["ETB"] else []) + ["_state"]:
            a = acc.setdefault(e, [0.0, 0.0, 0])
            a[0] += v * w
            a[1] += w
            a[2] += 1
    if len([e for e in acc if e != "_state"]) < 10:
        return None, f"{tid}: geography column not recognised; set geo_col= in data/sources.csv options"
    out = {e: {"value": (a[0] / a[1] if wcol else a[0]), "n": a[2]} for e, a in acc.items() if a[1]}
    meta = {"table": tid, "time": ind.get("time_label", ""), "statistic": col + (f" (weighted by {wcol})" if wcol else ""),
            "unit": ind["unit"], "source_url": cat.get("source_url", ""), "geo": "county", "label": cat.get("label", "")}
    return (out, meta), None


def compute_all():
    """Returns (indicators, values, problems). values: {indicator_id: {etb: number}}."""
    inds = read_csv(DATA / "indicators.csv")
    catalogue = {c["id"]: c for c in read_csv(STATS / "catalogue.csv")} if (STATS / "catalogue.csv").exists() else {}
    done, values, problems, metas = {}, {}, {}, {}
    for ind in inds:
        if ind["enabled"] != "yes":
            problems[ind["id"]] = ind["note"] or "not enabled"
            continue
        src = ind["source"]
        if src.startswith("ratio:"):
            continue
        cands = [c for c in sorted(catalogue) if fnmatch.fnmatch(c, src) and catalogue[c].get("status") == "ok"]
        if not cands:
            problems[ind["id"]] = f"no fetched table matches '{src}' yet"
            continue
        reasons = []
        for tid in cands:
            cat = catalogue[tid]
            if cat["type"] == "pxstat" and cat["geo_type"] not in ("etb", "county"):
                reasons.append(f"{tid}: no ETB or county breakdown")
                continue
            res, why = (_resolve_csv if cat["type"] == "csv" else _resolve_px)(ind, tid, cat)
            if res:
                done[ind["id"]] = res
                break
            reasons.append(why)
        if ind["id"] not in done:
            problems[ind["id"]] = "; ".join(reasons)[:400]
    for ind in inds:  # ratios, after their parts
        if ind["enabled"] != "yes" or not ind["source"].startswith("ratio:"):
            continue
        a, b = ind["source"][6:].split("/")
        if a not in done or b not in done:
            problems[ind["id"]] = f"needs {a} and {b}"
            continue
        per = float(ind["agg"].split(":")[1]) if ind["agg"].startswith("per:") else 1.0
        (na, ma), (nb, mb) = done[a], done[b]
        out = {e: {"value": na[e]["value"] / nb[e]["value"] * per, "n": 1} for e in na if e in nb and nb[e]["value"]}
        # one value per numerator year; the denominator uses its own matching year if it has one, else its latest
        sa, sb = ma.get("series") or {ma["time"]: {e: o["value"] for e, o in na.items()}}, mb.get("series") or {mb["time"]: {e: o["value"] for e, o in nb.items()}}
        series = {}
        for y, va in sa.items():
            vb = sb.get(y, sb[max(sb)])
            series[y] = {e: round(va[e] / vb[e] * per, 4) for e in va if vb.get(e)}
        done[ind["id"]] = (out, {"table": f"{ma['table']} ÷ {mb['table']}", "time": f"{ma['time']} / {mb['time']}".strip(" /"),
                                 "statistic": f"{a} per {int(per):,} {b}", "unit": ind["unit"], "source_url": "", "geo": "derived", "label": "",
                                 "series": series})
    for iid, (out, meta) in done.items():
        values[iid] = {e: round(o["value"], 4) for e, o in out.items()}
        metas[iid] = meta
    return inds, values, metas, problems
