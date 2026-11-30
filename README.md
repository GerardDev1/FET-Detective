# FET Detective

An independent research resource on Ireland's 16 Education and Training Boards (ETBs). Not an official website of SOLAS, ETBI or any ETB.

It links three kinds of evidence by ETB: **what each ETB has published** (policies, strategies, plans), **the context it works in** (population, deprivation, education levels) and **what is delivered** (SOLAS enrolments, CSO further education outcomes, equality groups). Strategies are mapped against the national FET strategy *Creating Futures 2026–2030*, and parliamentary questions naming each ETB are tracked.

The site has seven sections: **ETBs** (profiles and comparison), **Data** (indicators by year, and an explorer for every official table), **Documents**, **Strategies** (national strategies with links, and alignment), **Research** (a searchable library of published FET research), **Learner voice** (what Creating Futures commits to and what each ETB reports doing) and **About**.

## Run it
No server needed. Open `index.html`, or host the folder on any static host (GitHub Pages, Netlify, S3).

## Structure
```
index.html              page shell and metadata
assets/css/styles.css   one token set, light and dark
assets/js/data.js       GENERATED from data/*.csv, do not edit
assets/js/fulltext.js   GENERATED from data/fulltext/*.json, loaded on first search
assets/js/stats.js      GENERATED from data/stats/*.csv, loaded when the Data explorer opens
data/fulltext/          extracted page text for documents that were read
assets/js/app.js        routing, search, coverage, views
data/*.csv              the source of truth (edit these)
tools/build.py          validates the CSVs and generates data.js
tools/check_links.py    link checker and report
tools/extract_text.py   extract page text from a verified PDF for full-text search
tools/fetch_stats.py    official statistics from CSO PxStat and open CSVs -> data/stats/
tools/fetch_oireachtas.py  parliamentary questions naming an ETB -> data/stats/pq.csv
tools/indicators.py     turns tables into one value per ETB (used by build.py)
tools/draft_coverage.py reading list of pages per topic from extracted text
tools/track_changes.py  change log -> data/changes.csv
tests/                  contrast and accessibility (axe) checks
docs/ADMIN_GUIDE.md     how to add and update documents
docs/DATA_PIPELINE.md   official data: sources, indicators, alignment
docs/GITHUB_SETUP.md    repository, Pages, branch protection
docs/BACKEND_PLAN.md    options for an easy editing screen
docs/ACCESSIBILITY.md   audit results and the manual test checklist
.github/workflows/      optional automatic rebuild on GitHub
```

## Update the data
Edit the CSVs in `data/`, then run `python tools/build.py`. See `docs/ADMIN_GUIDE.md`.

## What the platform claims
- **Verified** means the document was opened and read, with reviewer, date and evidence recorded. **Located** means found on a source page, not opened.
- The Coverage page finds candidate documents by title. It does not assess policy coverage. Verified coverage appears only where a researcher recorded an assessment (`data/coverage.csv`).
- Research activity is not institutional performance. Do not rank ETBs by record counts.
- Official statistics are context, not a league table: ETBs are listed alphabetically, every figure names its table and year, and nothing is estimated.

## Tests
`python tests/test_pipeline.py`, `python tests/contrast.py` and `npm install && npm run test:a11y`. Both also run on GitHub for every pull request.

## Known limits
Full-text search covers only the documents listed in `data/fulltext/` (a handful so far). Official statistics are fetched by GitHub Actions (see docs/DATA_PIPELINE.md). SOLAS and CSO publish FET completions and outcomes for the State only, and FET enrolments by county of residence with Dublin as one county, so some ETB figures are missing. No WCAG 2.2 AA audit.
