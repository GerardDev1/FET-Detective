#!/usr/bin/env python3
"""Offline tests for the statistics pipeline (no internet needed). Run: python tests/test_pipeline.py
Builds small JSON-stat tables shaped like CSO PxStat output (one by ETB, one by county), a Pobal-style CSV and some
sample parliamentary questions, runs the real tools on a temporary copy of data/, and checks the results."""
import json, os, shutil, subprocess, sys, tempfile, csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
tmp = Path(tempfile.mkdtemp())
data = tmp / "data"
shutil.copytree(ROOT / "data", data, ignore=shutil.ignore_patterns("stats", "history", "changes.csv"))
os.environ["FD_DATA"] = str(data)
sys.path.insert(0, str(TOOLS))
raw = data / "stats" / "raw"
raw.mkdir(parents=True)
fails = 0


def check(cond, msg):
    global fails
    print(("PASS " if cond else "FAIL ") + msg)
    fails += not cond


def jsonstat(label, dims, value_fn):
    """dims: list of (id, label, [category labels], role)."""
    ids, size, dimension, role = [], [], {}, {}
    for did, dlab, cats, r in dims:
        ids.append(did); size.append(len(cats))
        cat = {"index": [f"c{i}" for i in range(len(cats))], "label": {f"c{i}": c for i, c in enumerate(cats)}}
        if r == "metric":
            cat["unit"] = {f"c{i}": {"label": "Number", "decimals": 0} for i in range(len(cats))}
        dimension[did] = {"label": dlab, "category": cat}
        if r: role.setdefault(r, []).append(did)
    values, total = [], 1
    for s in size: total *= s
    for i in range(total):
        combo, rem = [], i
        for s in reversed(size): combo.append(rem % s); rem //= s
        combo.reverse()
        values.append(value_fn({d[1]: d[2][k] for d, k in zip(dims, combo)}))
    return {"version": "2.0", "class": "dataset", "label": label, "updated": "2026-10-01T00:00:00Z", "id": ids, "size": size,
            "dimension": dimension, "role": role, "value": values}


ETBS = [r["name"].replace("Dún", "Dun") for r in csv.DictReader(open(data / "etbs.csv", encoding="utf-8"))]
# 1. A SOLAS-style table: statistic x year x ETB x sex
sol = jsonstat("Enrolments and Learners", [
    ("STATISTIC", "Statistic", ["FET Enrolments", "Learner Completions"], "metric"),
    ("TLIST(A1)", "Year", ["2023", "2024"], "time"),
    ("C01", "Education and Training Board", ETBS + ["All ETBs"], None),
    ("C02", "Sex", ["Both sexes", "Male", "Female"], None)],
    lambda c: (1000 + ETBS.index(c["Education and Training Board"]) * 10 if c["Education and Training Board"] in ETBS else 99999)
              * (2 if c["Statistic"] == "FET Enrolments" else 1) * (1 if c["Sex"] == "Both sexes" else 0.5) + (5 if c["Year"] == "2024" else 0))
(raw / "SOLTEST.json").write_text(json.dumps(sol))
# 2. A census-style table by local authority (Cork split into city and county, Dublin as a whole present too)
LAS = ["State", "Carlow", "Dublin", "Dublin City", "South Dublin", "Fingal", "Dún Laoghaire-Rathdown", "Kildare", "Kilkenny", "Laois", "Longford",
       "Louth", "Meath", "Offaly", "Westmeath", "Wexford", "Wicklow", "Clare", "Cork", "Cork City", "Cork County", "Kerry", "Limerick City and County",
       "Tipperary", "Waterford City and County", "Galway City", "Galway County", "Leitrim", "Mayo", "Roscommon", "Sligo", "Cavan", "Donegal", "Monaghan"]
cen = jsonstat("Population by county", [("STATISTIC", "Statistic", ["Population"], "metric"), ("TLIST(A1)", "Census Year", ["2022"], "time"),
                                       ("C03", "Administrative Counties", LAS, None)], lambda c: 100)
(raw / "CENTEST.json").write_text(json.dumps(cen))
# 3. Pobal-style ED file
with open(raw / "POBTEST.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["ED_ID", "ED_ENGLISH", "COUNTY_ENGLISH", "TOTPOP22", "ABS_SCORE22", "REL_SCORE22"])
    w.writerow([1, "Longford No. 1", "Longford", 1000, 1, -10]); w.writerow([2, "Mullingar", "Westmeath", 3000, 1, 2])
    for i, c in enumerate([x for x in LAS if x not in ("State", "Dublin", "Cork", "Longford", "Westmeath")]):
        w.writerow([10 + i, "ED", c, 500, 0, 1])
with open(data / "sources.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["id", "type", "url", "label", "enabled", "options", "notes"])
    w.writerows([["SOLTEST", "pxstat", "", "test", "yes", "", ""], ["CENTEST", "pxstat", "", "test", "yes", "", ""],
                 ["POBTEST", "csv", "https://example.org/p.csv", "test", "yes", "", ""]])
with open(data / "indicators.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["id", "label", "section", "source", "statistic", "filters", "agg", "unit", "time_label", "pillar", "enabled", "note"])
    w.writerows([["enr", "Enrolments", "provision", "SOL*", "enrol", "", "value", "learners", "", "", "yes", ""],
                 ["comp_m", "Completions, male", "provision", "SOLTEST", "complet", "Sex=Male", "value", "", "", "", "yes", ""],
                 ["pop", "Population", "context", "CENTEST", "", "", "sum", "", "", "", "yes", ""],
                 ["dep", "Deprivation", "context", "POBTEST", "auto:score", "", "wmean:auto:pop", "", "", "", "yes", ""],
                 ["ratio", "Per 1000", "provision", "ratio:enr/pop", "", "", "per:1000", "", "", "", "yes", ""],
                 ["off", "Off", "context", "", "", "", "sum", "", "", "", "no", "awaiting"]])

r = subprocess.run([sys.executable, str(TOOLS / "fetch_stats.py"), "--offline"], capture_output=True, text=True, env=os.environ)
print(r.stdout.strip()); check(r.returncode == 0, "fetch_stats --offline runs")
cat = {c["id"]: c for c in csv.DictReader(open(data / "stats" / "catalogue.csv", encoding="utf-8"))}
check(cat["SOLTEST"]["geo_type"] == "etb", "SOLAS-style table detected as by ETB")
check(cat["CENTEST"]["geo_type"] == "county", "census-style table detected as by county")
sol_rows = list(csv.DictReader(open(data / "stats" / "SOLTEST.csv", encoding="utf-8")))
check(len({r["ETB"] for r in sol_rows if r["ETB"]}) == 16, "all 16 ETBs matched by name (incl. 'Dublin and Dun Laoghaire', 'Mayo, Sligo and Leitrim')")

from indicators import compute_all
inds, vals, metas, probs = compute_all()
lw = 1000 + ETBS.index("Longford and Westmeath ETB") * 10
check(vals["enr"]["longford-westmeath"] == lw * 2 + 5, f"enrolments: latest year, Both sexes chosen automatically ({vals['enr'].get('longford-westmeath')})")
check(metas["enr"]["time"] == "2024", "latest year used")
check(vals["comp_m"]["longford-westmeath"] == lw * 0.5 + 5, "explicit filter Sex=Male respected")
check(vals["pop"]["cork"] == 200, f"Cork = Cork City + Cork County, parent 'Cork' not double counted ({vals['pop'].get('cork')})")
check(vals["pop"]["ddletb"] == 300 and vals["pop"]["cdetb"] == 100, "Dublin split: DDLETB 3 areas, CDETB 1; 'Dublin' total ignored")
check(vals["pop"]["galway-roscommon"] == 300, "Galway City + Galway County + Roscommon")
check(vals["pop"]["_state"] == 100, "State row kept separately")
check(abs(vals["dep"]["longford-westmeath"] - (-10 * 1000 + 2 * 3000) / 4000) < 1e-9, "deprivation is population-weighted across EDs")
check(abs(vals["ratio"]["longford-westmeath"] - (lw * 2 + 5) / 200 * 1000) < 1e-6, "ratio indicator")
check("off" in probs and "enr" not in probs, "disabled indicator reported, resolved ones not")

from fetch_oireachtas import patterns, match
items = [{"question": {"showAs": "To ask the Minister the funding for Longford and Westmeath Education and Training Board in 2025.", "date": "2026-11-12", "questionNumber": 101, "questionType": "written", "by": {"showAs": "A Deputy"}, "to": {"showAs": "Further and Higher Education"}}},
         {"question": {"showAs": "To ask about apprenticeships at Mayo, Sligo and Leitrim ETB and at CDETB.", "date": "2026-11-13", "questionNumber": 7}},
         {"question": {"showAs": "To ask about Dún Laoghaire ETB and Kerry ETB.", "date": "2026-11-14", "questionNumber": 8}},
         {"question": {"showAs": "To ask about education and training boards generally, and about Cork city.", "date": "2026-11-15", "questionNumber": 9}}]
m = match(items, patterns())
found = sorted((x["date"], x["etb"]) for x in m)
check(("2026-11-12", "longford-westmeath") in found, "PQ: full ETB name matched")
check(("2026-11-13", "mayo-sligo-leitrim") in found and ("2026-11-13", "cdetb") in found, "PQ: comma list and abbreviation matched")
check(("2026-11-14", "kerry") in found and not any(e == "ddletb" for _, e in found), "PQ: 'Kerry ETB' matched; partial 'Dún Laoghaire ETB' not taken as DDLETB")
check(not any(d == "2026-11-15" for d, _ in found), "PQ: generic mention matches no ETB")
check(m[0]["url"] == "https://www.oireachtas.ie/en/debates/question/2026-11-12/101/", "PQ: link to oireachtas.ie built")

# CSO name forms: 'Co.Carlow' and 'Carlow County Council' are Carlow; council suffixes never change the area
from fetlib import Geo
g = Geo()
check(g.unit_of("Co.Carlow")[0] == "kilkenny-carlow" and g.unit_of("Carlow County Council")[0] == "kilkenny-carlow", "Geo: 'Co.' and 'County Council' forms")
check(g.unit_of("Limerick City & County Council")[1] == "Limerick", "Geo: Limerick City & County Council is all of Limerick, not the city")
check(g.unit_of("Cork County Council")[1] == "Cork County" and g.unit_of("Fingal County Council")[0] == "ddletb", "Geo: Cork County and Fingal")
check(g.unit_of("Co.Dublin")[0] == "" and g.unit_of("Cork")[0] == "cork", "Geo: Dublin as a whole unassigned; 'Cork' not read as 'Co. rk'")

print("test data kept in", tmp) if os.environ.get("KEEP_TEST_DATA") else shutil.rmtree(tmp)
print("all passed" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
