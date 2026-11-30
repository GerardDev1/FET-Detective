# Putting FET Detective on GitHub (first time)

You don't need the command line for any of this. These steps use **GitHub Desktop**, a free app.

## Before you start: where should it live?
- Use **your own GitHub account** (or a project organisation you control), not an ETB's account, unless that ETB has agreed. The site says it is independent of SOLAS, ETBI and every ETB.
- **Public or private?** On a free GitHub account, the website (GitHub Pages) only works for **public** repositories. The data workflows work either way. A good plan: start private, check everything under “Before going public”, then switch to public.

## 1. Install and sign in (5 minutes)
1. Create an account at https://github.com if you don't have one.
2. Install GitHub Desktop from https://desktop.github.com and sign in with that account.

## 2. Publish the project (2 minutes)
1. Unzip the project somewhere permanent, e.g. `Documents/fet-detective`.
2. In GitHub Desktop: **File › Add local repository…** › choose that folder › **Add repository**. (The folder already has its history, so it is recognised straight away.)
3. Click **Publish repository**. Name: `fet-detective`. Leave **Keep this code private** ticked for now. Click **Publish**.

## 3. Switch on the automation (3 minutes, on github.com)
Open your repository on github.com (GitHub Desktop: **Repository › View on GitHub**), then:
1. **Settings › Actions › General**. Under *Workflow permissions* choose **Read and write permissions**, tick **Allow GitHub Actions to create and approve pull requests**, and click **Save**.
2. **Settings › Pages**. Under *Build and deployment › Source* choose **GitHub Actions**. (Only available once the repository is public, on a free account.)

## 4. Fetch the official data for the first time (5 minutes)
1. Click the **Actions** tab. If asked, click **I understand my workflows, go ahead and enable them**.
2. In the left list click **Refresh data**, then **Run workflow** (right) and, in the box for days, type `365`. Click the green **Run workflow**.
3. Wait for the green tick (a few minutes). Click the run to see a summary of every table: which ones have an ETB or county breakdown, and any errors.
4. The workflow commits the results. In GitHub Desktop click **Fetch origin**, then **Pull origin** to bring them to your computer.

From now on it runs by itself every Monday morning.

## 5. Everyday editing
- Edit CSVs in `data/` with Excel (save as **CSV UTF-8**) or directly on github.com (open the file, click the pencil).
- In GitHub Desktop, changed files appear on the left. Write a short summary (“Add LWETB alignment rows”) › **Commit to main** › **Push origin**.
- GitHub then validates the data (**Tests**), rebuilds it (**Rebuild data**) and republishes the site (**Deploy site**). A red cross on a run means something needs fixing. Click it and read the error, which names the file and row.

## What each workflow does
| Workflow | When | What |
|---|---|---|
| Tests | every push and pull request | validates the data, offline pipeline tests, colour contrast, accessibility |
| Rebuild data | a file in `data/` changes | regenerates the site data and the change log |
| Refresh data | Mondays, or on demand | fetches CSO, Pobal and Oireachtas data, records changes, rebuilds |
| Link check | Mondays, or on demand | tests every document link |
| Deploy site | after any of the above | publishes to GitHub Pages |

**Branch protection:** if you later require pull requests for `main` (Settings › Branches), the Refresh and Rebuild workflows can no longer commit directly. Either allow GitHub Actions to bypass the rule, or keep `main` unprotected while you are the only editor.

## Letting Claude work on the repository
In claude.ai, connect GitHub (Settings › Connectors). Claude can then open the repository, read the fetched data in `data/stats/`, finish the indicator set-up and push changes for you to review.

## Before going public
- **Licence.** Add a `LICENSE` file for the code (MIT is common) and state how others may reuse your research data.
- **Extracted text.** `data/fulltext/` holds text from other organisations' documents. The site only shows short snippets with a page number and links to the original. If in doubt, keep that folder private.
- **Contact address** for corrections (`meta.contact` in `tools/build.py`).
- **Personal data.** None beyond names of public office-holders as published by the ETBs. Parliamentary questions name TDs and Senators, which is published parliamentary record.
