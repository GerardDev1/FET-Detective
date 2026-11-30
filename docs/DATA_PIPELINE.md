# Official data: how it gets in, and how to change it

FET Detective now has three layers, joined by ETB:

| Layer | Question it answers | Files |
|---|---|---|
| Documents | What has each ETB published? | `data/documents.csv`, `coverage.csv`, `alignment.csv` |
| Context and need | Who lives in each ETB area? | Pobal HP Deprivation Index, Census tables |
| Provision and outcomes | What is delivered, and what happens next? | SOLAS PLSS tables and CSO Further Education Outcomes on PxStat, `data/equality.csv` |

Plus two signals: parliamentary questions that name an ETB (Oireachtas API) and a change log.

## Where the numbers come from

| Source | How | Licence |
|---|---|---|
| SOLAS FET Facts and Figures (tables `SOL…`) | CSO PxStat API, JSON-stat | CC BY 4.0 |
| CSO Further Education Outcomes (`FEO…`), `PPO…`, `IEWA23` | CSO PxStat API | CC BY 4.0 |
| Pobal HP Deprivation Index 2022 | CSV from data.gov.ie / pobal.ie | CC BY 4.0 |
| Learners with disabilities, Traveller learners | Typed in from SOLAS “This is FET” PDFs (`data/equality.csv`), with page numbers | SOLAS publication |
| Parliamentary questions | api.oireachtas.ie | Oireachtas (Open Data) PSI Licence |

## The tools (run from the project folder)

```
python tools/fetch_stats.py              # download every table in data/sources.csv into data/stats/
python tools/fetch_oireachtas.py         # parliamentary questions naming an ETB -> data/stats/pq.csv
python tools/draft_coverage.py           # reading list of pages per topic -> data/coverage_candidates.csv
python tools/track_changes.py            # what changed since last time -> data/changes.csv
python tools/build.py                    # validate everything and regenerate the site data
python tests/test_pipeline.py            # offline tests of all of the above
```

You don't have to run these yourself: the **Refresh data** workflow on GitHub runs them every Monday and commits the result. See `GITHUB_SETUP.md`.

## Adding a new statistics table

1. Find it: `python tools/fetch_stats.py --discover "highest level of education, apprenticeship"`. This searches CSO PxStat and data.gov.ie and writes `data/stats/discover.csv`. You can also browse https://data.cso.ie and copy the table code from the address bar.
2. Add a row to `data/sources.csv`: `id` = the table code, `type` = `pxstat`, `enabled` = `yes`.
3. Fetch it: `python tools/fetch_stats.py CODE`. The output says whether it has an ETB or county breakdown.
4. See its categories: `python tools/fetch_stats.py --show CODE`.
5. Add a row to `data/indicators.csv` (below) and run `python tools/build.py`. Any problems are printed as `note:` lines and listed on the site's Data page.

## indicators.csv

| Column | Meaning |
|---|---|
| `source` | A table code (`FEO14`), a pattern (`SOL*` = the first SOL table that works), or `ratio:a/b` for one indicator divided by another |
| `statistic` | Text matched against the table's Statistic (e.g. `enrol`). For CSV sources: a column name, or `auto:pop` / `auto:score` |
| `filters` | `Dimension=Category;Dimension=Category`, e.g. `Sex=Female`. Any dimension you don't filter is set to its total (“Both sexes”, “All ages”). If there is no obvious total, the build tells you which filter to add |
| `agg` | `value` or `sum` (counties are added up into ETB areas), `wmean:<weight>` (weighted average), `per:1000` (for ratios) |
| `section` | `context`, `provision` or `outcomes`: where it appears on profiles |
| `enabled` | `yes` or `no` |

### Safety rules built in
- County figures are added into ETBs using `data/geo.csv`. “Dublin” as a whole is never assigned (it spans CDETB and DDLETB); “Cork” is dropped when “Cork City” and “Cork County” are both present, so nothing is counted twice.
- Rates, percentages and averages are never added across counties. The build refuses and says why.
- If a choice is ambiguous (two statistics match, no clear total), the indicator stays empty and the reason is shown. Nothing is estimated.

## What the official tables can and can't give (checked 30 November 2026)

The whole CSO catalogue was scanned. **No SOLAS (SOL) or Further Education Outcomes (FEO) table on PxStat has an ETB dimension.** What that means for the indicators:

| Indicator | Table | Geography | Note |
|---|---|---|---|
| `population` | FY003A (Census 2022) | local authority, added into ETBs | all 16 ETBs |
| `pop_15plus`, `attain_lower_secondary`, `attain_lower_secondary_pct` | SAP2022T10T4CTY (Census 2022) | local authority | all 16 ETBs. Covers people aged 15+ **who have finished full-time education** |
| `fet_enrolments`, `fet_per_1000` | SOL07 | county of **residence** | 14 ETBs. Dublin is published as one county, so CDETB and DDLETB have no figure. Counts learners living in the area, wherever they study |
| `deprivation` | Pobal HP Index 2022 | electoral division | fetched by the weekly GitHub run (the Pobal site could not be reached from the Claude session that set this up) |
| `fet_completions`, `fe_continuing`, `appr_outcomes` | SOL01/09–12, FEO tables | State only | disabled; nothing to break down by ETB |

The national-only tables (SOL02, SOL14–17, FEO06, FEO14, PPO02, PPO08, IEWA23) are still fetched, so they're ready if a per-ETB version is published or national context is wanted.

Filters can add up several categories: `Highest Level of Education Completed=No formal education|Primary education|Lower secondary`.

If the deprivation figure looks wrong after the first GitHub run, run `python tools/fetch_stats.py --show POBAL_HP2022` and set `geo_col=` and the column names explicitly.

## Strategy alignment (`data/alignment.csv`)

One row per ETB, *Creating Futures* pillar and document: what the plan commits to, in your own words, and the page. The rows for DDLETB and GRETB were drafted from their extracted Service Plans and are marked `under_review` until a person checks them. Change `status` to `verified_coverage` once checked. The build then requires `commitment`, `page`, `reviewed_at` and `assessor`.

## Equality figures (`data/equality.csv`)

These are typed in from SOLAS PDFs because they aren't (yet) on PxStat. Every row has the source, page and checked date. Add new years as new rows; don't overwrite old ones.
