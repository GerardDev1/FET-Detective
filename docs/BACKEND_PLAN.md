# Plan: an easy way to update FET Detective

Goal: add, edit and remove research, learner voice entries, documents, strategies and facts, and upload files, without editing CSVs by hand or using the command line.

## What you have today

Everything lives in CSV files in `data/`. GitHub rebuilds the site whenever a CSV changes, and the build checks every row, so a mistake is caught before it goes live. You can already edit any CSV on github.com: open the file, click the pencil, edit, and **Commit changes**. That works, but long rows are awkward to edit in a browser text box.

## Recommended path, in three steps

### Step 1 (now, no new tools): edit in a spreadsheet
Open a CSV from `data/` in Excel, edit it, and save as **CSV UTF-8**. Upload it back on github.com with **Add file › Upload files**, which replaces the old version. The automation re-runs the checks and rebuilds the site. Good for adding a batch of research reports at once.

### Step 2 (recommended next): an Admin page inside the site
Add an `#admin` page to FET Detective itself:

- **Forms, not CSV.** One form per record type (research item, learner voice entry, document, strategy, fact), with dropdowns for ETB, pillar, status and type, so values are always valid.
- **Edit and delete.** A searchable list of existing records with Edit and Delete buttons.
- **Uploads.** Upload a PDF; it is saved to a `files/` folder in the repository and its link is filled in for you. For documents other organisations publish, keep linking to the original rather than re-hosting it.
- **Saving.** Each save becomes a GitHub commit (with a message such as "Add research: National Skills Bulletin 2026"), using GitHub's own API. Nothing to host or pay for, and the full history of every change stays in GitHub.
- **Sign-in.** You paste a GitHub *fine-grained personal access token* once, limited to this one repository and to file contents only. It is kept in your browser, never in the site's code, and visitors without it see no admin features.
- **Same checks.** The form runs the same rules as `tools/build.py` before saving, and the GitHub build runs them again.

Effort: a few hours of work for Claude, plus a few minutes for you to create the token. It suits one or two editors.

### Step 3 (only if several people edit): a proper backend
If colleagues need their own logins, an approval step before changes go live, or large file storage, move the data to a hosted database with authentication (for example Supabase, which has a free tier). The site then reads from the database, and the CSV column names carry over directly, so the move is an import rather than a rebuild. This adds a service to look after, so it's only worth it once more than one or two people are editing.

## Off-the-shelf alternatives considered
Git-based content managers such as Decap CMS can give a ready-made admin screen on GitHub Pages, but they are designed around Markdown, YAML and JSON files rather than CSV. Using one would mean converting the data files and the build, which is more change than the custom Admin page in step 2.

## Decision needed
Say which step you'd like, and whether anyone besides you will edit. Step 2 is the recommended next move.
