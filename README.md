# Zapier App Directory Watch: n8n Workflow and GitHub Action

An importable **n8n workflow** and matching **GitHub Action** that run the [Zapier App Directory Scraper](https://apify.com/benthepythondev/zapier-app-directory-scraper) Apify Actor on a schedule, keep unseen Zapier app cards for 30 days, send a digest to Slack and append normalized rows to Google Sheets. It is built for SaaS partnership and biz-dev teams, integration market researchers, agencies and automation builders who watch the public Zapier app directory.

The workflow calls the listed Apify Actor with one API token. It needs no Zapier login, no cookie, no database, no Airtable base and no LLM provider key. If no app is new, the Code node returns no items and the Slack and Sheets nodes are skipped. This project is not affiliated with or endorsed by Zapier.

## What is in this repository

- `workflows/zapier-app-directory-watch.json`: importable n8n workflow with sticky notes, a Set node for every setting, an HTTP Request to the Actor run-sync endpoint, a Code node with 30-day app URL dedupe and digest builder, a Slack digest node and a Google Sheets append node.
- `action.yml` and `scripts/run_zapier_apps.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, apply the same dedupe, and write a JSON array, a flat CSV and a plain-text digest.
- `examples/raw-run.json`: five raw rows returned by a live Actor run on 17 December 2026 (run `LgmiFHnf9qGymeOqi`, dataset `CVckpjj7FJOHgbsJo`).
- `examples/real-run.json`: the five normalized app rows from that live run, starting with Google Sheets.
- `examples/input-real-run.json`: the input used for that live run.
- `data/actor.json`: snapshot of the public Apify Store metadata and current pay-per-event pricing, checked by `scripts/generate_snapshot.py --check`.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI, a mock Apify endpoint, the real-run fixtures and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never paste a token into the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/zapier-app-directory-watch.json`.
3. Open **Set watch settings** and edit the values. The defaults read `https://zapier.com/apps`, request up to 25 app cards per URL, dedupe for 30 days and carry a Slack webhook placeholder.
4. Select your Header Auth credential on **Run Zapier App Directory Scraper**.
5. Replace the Slack webhook URL in **Set watch settings** and the Google Sheet ID on **Append to Google Sheets**. Disable either destination node if you only need one.
6. Click **Execute workflow** once to confirm rows. The first run treats every returned app as new, so use it to seed the snapshot, then activate **Daily schedule**.

## Watch settings

| Setting | Default | What it does |
|---|---|---|
| `searchUrls` | `https://zapier.com/apps` | Zapier directory, search or category URLs, one per line or comma separated. Up to 20 URLs on zapier.com. |
| `maxResults` | `25` | Maximum app cards returned for each URL, 1 to 1000. Applies separately to every URL. |
| `dedupeDays` | `30` | Days a seen app URL stays suppressed in n8n workflow static data or the CLI state file. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

The HTTP Request sends `searchUrls` as an array plus `maxResults` to the Actor input schema. `dedupeDays` runs in the Code node after the Actor saves rows.

## Output fields

Each new app becomes one row with these fields:

| Field | Example |
|---|---|
| `app_key` | `zapier:zapier.com/apps/google-sheets/integrations` |
| `title` | `Google Sheets` |
| `url` | `https://zapier.com/apps/google-sheets/integrations` |
| `description` | `Create, edit, and share spreadsheets wherever you are with Google Sheets, and get automated insights from your data.` |
| `source` | `zapier-app-directory-scraper` |
| `kind` | `integrations` |
| `index` | `1` |
| `input_url` | `https://zapier.com/apps` |
| `source_url` | `https://zapier.com/apps` |

The workflow's Slack digest lists new apps alphabetically by title and clips each description to 240 characters; the CLI digest keeps the Actor's row order with the same 240-character clip and both end with the Actor link.

## Duplicate prevention

The workflow stores seen app keys in n8n workflow static data for 30 days. The key is the normalized app URL: lowercase host without `www.`, lowercase path without a trailing slash, query and fragment removed. Google Sheets and Gmail stay suppressed across daily runs until the window expires. The GitHub Action and CLI keep the same keys in `state_path`.

Because the workflow deduplicates after the Actor returns rows, a scheduled run still pays Actor per-row charges for rows you saw on an earlier day. Keep `searchUrls` narrow and `maxResults` small to control spend.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: Zapier app directory watch

on:
  schedule:
    - cron: "0 8 * * 1-5"
  workflow_dispatch:

jobs:
  zapier-apps:
    runs-on: ubuntu-latest
    steps:
      - uses: benthepythondev00/zapier-app-directory-scraper-n8n-workflow@v1.0.0
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          search_urls: |
            https://zapier.com/apps
            https://zapier.com/apps/productivity
          max_results: "25"
          only_new: "true"
          state_path: zapier-apps-seen.json
          output_path: zapier-apps.json
          csv_path: zapier-apps.csv
```

The Action writes the JSON array to `output_path`, the flat CSV to `csv_path` and exposes four outputs: `count`, `digest`, `output_path` and `csv_path`. Commit the state file or cache it between runs when you enable `only_new`.

Run the same runner locally with Python 3.9 or newer:

```bash
APIFY_TOKEN=your_token python3 scripts/run_zapier_apps.py \
  --search-urls "https://zapier.com/apps" \
  --max-results 25 \
  --only-new \
  --output zapier-apps.json \
  --csv-output zapier-apps.csv
```

Add `--dry-run` to print the Actor input without making a request.

## Cost and data source

The workflow, Action and runner code are MIT licensed and free. Apify bills the Actor separately under pay-per-event pricing. Every run charges one start event plus one result event for each app card saved to its dataset.

As of 17 December 2026, the [Actor page](https://apify.com/benthepythondev/zapier-app-directory-scraper) listed the Actor from $2.40 per 1,000 results. On the Free plan the event prices are $0.00005 per run start and $0.003 per saved row ($3 per 1,000 rows); paid plans get lower rates down to $0.0021 per row on Diamond. A run saving 5 rows cost about $0.015 in event charges. Check the Actor page for current rates before your first paid run.

The Actor reads public Zapier directory pages and app cards. It does not log in, does not execute JavaScript, does not follow item pages and does not paginate. `maxResults` caps rows separately for each URL, and a page without accepted cards returns no rows. The Actor sends a single `{"status": "no_results"}` marker when a page has no accepted cards; the workflow removes that marker and returns no items.

The Zapier [robots.txt](https://zapier.com/robots.txt) allows the public `/apps` directory pages used here and disallows `/api/` and account paths. The runner and Actor only request public directory pages. Keep request volume modest and review the current [Zapier Terms of Service](https://zapier.com/legal/terms-of-service) and [Acceptable Use Policy](https://zapier.com/legal/acceptable-use-policy) before production use. The descriptions are Zapier directory copy, not verified product claims about compatibility or quality.

## Compared with other options

| Option | What it offers | How this repository differs |
|---|---|---|
| [intius/evp-zapier-app-directory-scraper](https://github.com/intius/evp-zapier-app-directory-scraper) | Quick-start kit with an n8n workflow that runs the `evpp/zapier-app-directory` Actor every morning and posts fresh dataset items to a webhook. | Keeps its own snapshot in the workflow, drops seen app URLs for 30 days, ranks a plain-text digest to Slack, appends Google Sheets rows and ships a GitHub Action in the same package. |
| [evpp/zapier-app-directory](https://apify.com/evpp/zapier-app-directory) | Apify Actor that calls Zapier's public JSON API for app names, categories, vendor domains, usage counts, popularity ranks and flags. | Uses the `benthepythondev` Actor over HTTP and adds schedule-ready n8n and Action delivery with dedupe and Slack. Its page states that `searchTerm` stops after 3,000 apps; this package makes no claim to that breadth and returns only the card fields our Actor exports. |
| [datascrapers/zapier-apps-scraper](https://apify.com/datascrapers/zapier-apps-scraper) | Apify Actor with category, subcategory, sort and URL targeting and optional trigger, action and integration enrichment. | Works from directory, search or category URLs, documents plainly that the Actor does not follow item pages, and adds n8n and Action delivery with dedupe, Slack and Sheets. |
| [b2b_lead_generation/zapier-app-directory-scraper](https://apify.com/b2b_lead_generation/zapier-app-directory-scraper) | Apify Actor that collects apps from category slugs with a hard max of 1000 and a request delay. | Runs on a schedule with 30-day seen app tracking, Slack digest, Google Sheets rows and a state-file Action; no category slug input is needed, plain Zapier URLs are used. |
| [corent1robert/zapier-app-directory-developer-contacts](https://apify.com/corent1robert/zapier-app-directory-developer-contacts) | Apify Actor that exports Zapier publishers with public emails, phones, sites and categories. | Stays on directory app cards and workflow delivery, and makes no email, phone or publisher-contact claims. |
| [fanndev/automation-marketplace-scraper](https://apify.com/fanndev/automation-marketplace-scraper) | Apify Actor covering n8n templates, Zapier apps, Make templates, LangChain prompts and the AutoGPT store. | Focuses on Zapier app cards and two delivery paths instead of multi-marketplace collection. |

## FAQ

### What does the workflow return?

One row per unseen Zapier app card with `app_key`, `title`, `url`, `description`, `source`, `kind`, `index`, `input_url` and `source_url`. The Slack digest lists the new apps with their Zapier URLs and a short description.

### Does it send only new apps?

Yes. The Code node stores seen app URLs in n8n workflow static data for 30 days. Repeated runs skip apps already seen in that window and send nothing when no new apps remain.

### Does it need a Zapier login or API key?

No. The Actor reads public Zapier directory pages without a Zapier account, login or cookie. The only external credential is an Apify API token.

### Does it need a database or LLM key?

No. State lives in n8n workflow static data or a JSON state file for the Action and CLI. Slack and Google Sheets are optional destinations. There is no database, Airtable base or AI provider key.

### How much does a run cost?

Apify pay-per-event pricing applies: one start event plus one result event for each app card saved to the dataset. On the Free plan on 17 December 2026 that is $0.00005 per run start and $0.003 per saved row. The exact rates are on the [Zapier App Directory Scraper Actor page](https://apify.com/benthepythondev/zapier-app-directory-scraper). Dedupe runs after rows are saved, so narrow `searchUrls` and `maxResults` to control spend.

### Can I scan a Zapier category or search page?

Yes. Paste any public Zapier directory, search or category page URL into `searchUrls`, one per line or comma separated. Up to 20 URLs on zapier.com are accepted by the workflow and runner. `maxResults` applies separately to each URL.

### Why do I see fewer apps than `maxResults`?

The Actor reads the cards present in one response and does not paginate or follow item pages. A capped page, a category with few cards or a page whose cards are rendered differently can return fewer rows. Inspect `source_url` in the dataset before treating a short page as the whole directory.

### What happens when Zapier returns no cards?

The Actor returns a single `{"status": "no_results"}` marker or fails with an error when a page fails. The Code node removes the marker and returns no items, so no Slack message or Sheets row is sent. If the Actor run fails, the endpoint returns an error and the n8n HTTP Request node stops the workflow, so no stale alert is sent.

### How is this different from the quick-start kit for evpp/zapier-app-directory?

That kit sends fresh dataset items to a webhook from a different Actor. This package wraps the `benthepythondev` Actor, keeps a 30-day seen-app snapshot, posts a formatted Slack digest, appends Google Sheets rows and ships a GitHub Action with JSON and CSV output.

## Development

```bash
python3 -m unittest discover -s tests -v
node tests/workflow_code_harness.mjs
python3 scripts/generate_snapshot.py --check
```

The test suite validates the workflow structure, input mapping, empty-result handling, 30-day deduplication, digest format, mock HTTP requests, the committed real run, the live Actor snapshot and prohibited-link checks.

## Attribution

Built on the **Zapier App Directory Scraper - Integration Data** Actor by benthepythondev on Apify: [https://apify.com/benthepythondev/zapier-app-directory-scraper](https://apify.com/benthepythondev/zapier-app-directory-scraper). Use the Actor page for the live input schema, output schema and pricing.
