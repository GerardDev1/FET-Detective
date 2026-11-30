"""Shared helpers for the FET Detective data tools: reading CSVs, matching ETB and county names, HTTP.
Standard library only."""
import csv, json, os, re, time, unicodedata, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("FD_DATA") or ROOT / "data")  # FD_DATA lets the tests run on a copy
STATS = DATA / "stats"
UA = "FET-Detective/1.0 (independent research; https://github.com/)"


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def norm(s):
    """Lower case, no accents, no punctuation: 'Dún Laoghaire-Rathdown' -> 'dunlaoghairerathdown'."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bco\.\s*|\bco\s+", "", s)  # 'Co. Cork', 'Co.Cork', 'Co Cork'

    return re.sub(r"[^a-z0-9]", "", s)


def etb_key(s):
    """'Longford and Westmeath Education and Training Board' -> 'longfordwestmeath'."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"education\s+(and|&)\s+training\s+board|\betb\b|\band\b|&", " ", s)
    return re.sub(r"[^a-z0-9]", "", s)


class Geo:
    """Maps labels found in statistical tables to ETB ids, using data/etbs.csv and data/geo.csv."""

    def __init__(self):
        self.etbs = read_csv(DATA / "etbs.csv")
        self.etb_by_key = {}
        for e in self.etbs:
            self.etb_by_key[etb_key(e["name"])] = e["id"]
            self.etb_by_key[norm(e["abbr"])] = e["id"]
        self.etb_by_key[etb_key("City of Dublin")] = "cdetb"
        self.units = {}  # normalised label -> (etb, canonical label, part_of)
        for g in read_csv(DATA / "geo.csv"):
            for lab in [g["label"]] + [a for a in g["aliases"].split(";") if a.strip()]:
                self.units[norm(lab)] = (g["etb"], g["label"], g["part_of"])

    def etb_of_name(self, label):
        return self.etb_by_key.get(etb_key(label))

    def unit_of(self, label):
        """'Carlow County Council' falls back to 'Carlow' when it is not listed itself."""
        n = norm(label)
        if n in self.units:
            return self.units[n]
        for suffix in ("council", "countycouncil"):  # 'Limerick City & County Council' -> 'Limerick City & County'
            if n.endswith(suffix) and n[: -len(suffix)] in self.units:
                return self.units[n[: -len(suffix)]]
        return None

    def classify(self, labels):
        """Decide whether a list of category labels is a list of ETBs or of counties.
        Returns ('etb', {label: etb}) or ('county', {label: etb}) or (None, {})."""
        etb_map = {l: self.etb_of_name(l) for l in labels}
        etb_map = {l: e for l, e in etb_map.items() if e}
        if len(set(etb_map.values())) >= 8:
            for l in labels:
                u = self.unit_of(l)
                if u and u[0] == "_state":
                    etb_map[l] = "_state"
            return "etb", etb_map
        found = {l: self.unit_of(l) for l in labels}
        found = {l: u for l, u in found.items() if u}
        if len([u for u in found.values() if u[0] and u[0] != "_state"]) >= 15:
            present = {u[1] for u in found.values()}
            out = {}
            for l, (etb, canon, part_of) in found.items():
                if not etb:
                    continue  # e.g. 'Dublin' as a whole: split across two ETBs, never assigned
                # drop a parent (e.g. 'Cork') when its parts ('Cork City', 'Cork County') are in the same table
                if any(u[2] == canon for u in found.values()):
                    continue
                out[l] = etb
            return "county", out
        return None, {}


def http_get(url, tries=3, timeout=90, accept=None):
    """GET with retries. Raises the last error."""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
            if isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403, 404):
                break
            time.sleep(2 * (i + 1))
    raise last


def http_json(url, **kw):
    return json.loads(http_get(url, **kw).decode("utf-8-sig"))
