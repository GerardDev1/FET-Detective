# Adding and updating documents

The site is static (HTML, CSS, JavaScript). **The CSV files in `data/` are the source of truth.** You edit those in Excel or Google Sheets, run one command, and the site updates. `assets/js/data.js` is generated; never edit it by hand.

## Everyday workflow (about 2 minutes per batch)
1. Open `data/documents.csv` in Excel or Google Sheets.
2. Add a row per document. Required columns: `id`, `etb`, `title`, `doc_type`, `url`, `status`, `checked`.
3. Run `python tools/build.py`. It checks every row and tells you exactly what to fix (for example a mistyped ETB id or a verified record with no evidence).
4. Reload `index.html` to see the change. Publish the folder.

### Rules for a row
| Column | What to enter |
|---|---|
| `id` | Permanent and unique: ETB prefix plus number, e.g. `lwetb-0060`. Never reuse or renumber. |
| `etb` | An `id` from `etbs.csv` (e.g. `longford-westmeath`). |
| `doc_type` | policy, procedure, guideline, strategy, service_plan, annual_report, financial_statements, performance_agreement, qqi_report, report, webpage |
| `category` | One of the categories in `topics.csv`, or "Strategy and reporting". |
| `url` | The original source link. Never host copies of documents. |
| `published` | Only a confirmed publication date (YYYY-MM-DD). Leave blank otherwise. |
| `uploaded` | Upload month if it comes from the file path (YYYY-MM). |
| `status` | `located` (found, not opened), `verified` (opened and read), `under_review`, `outdated`. |
| `checked` | The date you confirmed it on its source (YYYY-MM-DD). |
| `superseded_by` | The `id` of the newer document, if any. |
| `review_due` | A date to revisit it. The site flags "Review due" after this date. |

A **verified** record must also have `content_reviewed=yes`, `reviewed_at`, `reviewer` and `evidence_notes`. The build refuses it otherwise. This is what keeps the Verified badge meaningful.

### Other files
- `facts.csv`: one profile fact per row (ETB, field, HTML text with its source named, checked date, optional `source_url`).
- `coverage.csv`: a researcher's assessment of whether a document really covers a topic: status (`verified_coverage`, `located`, `under_review`, `not_located`, `outdated`, `not_assessed`), the `doc_id`, an evidence excerpt, page number, reviewer and confidence. Until rows exist here, the Coverage page only offers candidate documents.
- `topics.csv`: topics and the title patterns used to find candidates. `synonyms.csv`: related search terms.
- `etbs.csv`: set `policy_list_itemised` to `yes` once an ETB's policy list has been fully recorded.
- `national.csv`: national strategies. `url` is the official page, `doc_url` the document itself, `phase` is `current`, `in_development` or `previous`, and `summary` is a short description in your own words.
- `research.csv`: the Research library. One row per publication: `id` (r001, r002…), title, authors, publisher, year (four digits or blank), type (e.g. Statistics, Evaluation, Learner voice), `topics` separated by `;`, `pillar` (an id from `pillars.csv`), `etb` (only if the work is by or about one ETB), `url` to the original, a one-line `summary` in your own words, the `source_page` where you found it, and the `checked` date.
- `learner_voice.csv`: one row per ETB describing how it hears learners: `mechanisms` separated by `;` (these become the filter buttons on the Learner voice page), `practice` in your own words, the source and page, a link to the ETB's own report, and a `status` (`under_review` until checked against the ETB's report, then `verified_coverage`).
- `alignment.csv`: what an ETB's strategy or plan commits to under each *Creating Futures* pillar, with page (see `DATA_PIPELINE.md`).
- `pillars.csv`: the four pillars plus "enabling functions". The `pillar` column in `topics.csv` maps each policy topic to one.
- `equality.csv`: per-ETB figures typed in from SOLAS reports, with source, page and checked date.
- `sources.csv` and `indicators.csv`: which official tables to fetch and how to turn them into ETB figures (see `DATA_PIPELINE.md`).
- `geo.csv`: which counties and local authorities make up each ETB area.
- Generated, don't edit: `data/stats/`, `changes.csv`, `history/`, `coverage_candidates.csv`.

## Keeping links healthy
`python tools/check_links.py` tests every URL and writes `data/link_report.csv`. Add `--update` to stamp `last_link_check` on the records that respond. Many ETB sites refuse automated requests; those show as "blocked", not "broken". Open them in a browser before changing anything.

## Convenience options, simplest first
1. **CSV plus script (what this folder does).** No accounts or servers. Best for one or two researchers.
2. **Google Sheets as the editing surface.** Keep the same columns in a shared Sheet, download each tab as CSV into `data/`, run the build. Good when several people add records and you want comments and version history.
3. **GitHub, with automation.** Put the folder in a GitHub repository with GitHub Pages. `.github/workflows/build.yml` re-runs the build whenever a CSV changes, so an editor can change a file in the browser and the site rebuilds itself. Pull-request review gives you an audit trail and a place to challenge a record before it goes live.
4. **A database and admin screen (later).** If you need logins, an approval workflow, uploaded PDFs, scheduled link checks and full-text search, move to a hosted database such as Supabase or Airtable with a small admin form. Keep the same column names and the migration is a straight import.

## Full-text search
For a document you have opened and verified: `python tools/extract_text.py <doc_id> path/to/file.pdf`, then `python tools/build.py`. The search then shows passages with page numbers and links to the original. Only do this for documents whose terms allow it. The record's file name must be the document the record links to; if you are unsure, download from the record's URL. Scanned PDFs need OCR first.

## Recording a coverage assessment
Start from the reading list: `python tools/draft_coverage.py` lists pages in the extracted documents where each topic's terms appear (also shown in Coverage cells as "passages to review"). It is a reading list, never an assessment.

Open the document, find where it addresses the topic, and add a row to `data/coverage.csv`: ETB, topic (from `topics.csv`), status, `doc_id`, a short evidence excerpt in your own words, the page, date, your name as assessor, and confidence. `verified_coverage` requires evidence and page. If the document only says a policy is planned or exists elsewhere, use `under_review` and say so.

## Full-text search at scale (later)
Search currently reads titles, topics and profile text. To search inside documents, extract text from verified PDFs (for example with `pdftotext` per page), store each page's text with the record `id`, and index it (Pagefind is a good static option, no server). Page numbers then come for free and can feed `coverage.csv` evidence.

## Corrections
Put a contact address in `meta.contact` in `tools/build.py` (and the Method page prompts for one). Correct the record, set `checked`, and rebuild.
