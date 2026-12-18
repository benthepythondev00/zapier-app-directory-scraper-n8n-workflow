# Listing research: Zapier App Directory Watch with n8n, Slack, Google Sheets and a GitHub Action (github)

Date: 2026-12-17
Store: github

## Search terms

- `zapier app directory scraper n8n`: rank before: not found of 1 (GitHub repository search 2026-12-17; the only result is intius/evp-zapier-app-directory-scraper, a quick-start kit for a different Apify Actor)
- `zapier app directory n8n`: rank before: not found of 1 (GitHub repository search 2026-12-17)
- `zapier directory scraper`: rank before: not found of 2 (GitHub repository search 2026-12-17; results are intius/evp-zapier-app-directory-scraper and gorkhaGit/zapier-partner-b2b-enricher)
- `zapier n8n workflow`: rank before: not found of 310 (GitHub repository search 2026-12-17)
- `zapier app directory`: our Actor `benthepythondev/zapier-app-directory-scraper` rank before: #7 of 50 (Apify Store API search 2026-12-17); `zapier`: #45 of 50; `zapier app`: #18 of 50; `zapier apps`, `zapier scraper`, `zapier integrations` and `app directory scraper`: not found in the top 50
- `zapier app directory` in n8n templates: rank before: not found of 1 (n8n template search returned template 18035, a Google reviews triage workflow, not a directory watcher)
- Target repository `benthepythondev00/zapier-app-directory-scraper-n8n-workflow` was free on 2026-12-17 (`gh api repos/benthepythondev00/zapier-app-directory-scraper-n8n-workflow` answered 404)

## Rivals

- [evpp/zapier-app-directory](https://apify.com/evpp/zapier-app-directory): "Scrape and export the Zapier app directory as a clean JSON API: integration names, categories, usage counts, vendor domains, API docs, and popularity ranks."; from `$2.00` per 1,000 results on Free; 2 total users, 1 monthly user, no ratings; leads with the Zapier JSON API, `searchTerm` and `category` filters and an intius quick-start kit whose n8n workflow posts fresh rows to a webhook.
- [datascrapers/zapier-apps-scraper](https://apify.com/datascrapers/zapier-apps-scraper): "Scrape Zapier’s app directory by category, subcategory, sort (popularity, premium, beta, recently launched), or URL. Optionally enrich each app with triggers, actions, and integrations."; from `$1.43` per 1,000 apps scraped on Free; 2 total users, 1 monthly user, no ratings; leads with category, subcategory, sort and URL targeting plus optional trigger, action and integration enrichment.
- [b2b_lead_generation/zapier-app-directory-scraper](https://apify.com/b2b_lead_generation/zapier-app-directory-scraper): "Collect Zapier apps by category. Input category slugs and max items, then export app names and integration URLs to JSON, CSV, or Excel."; from `$2.99` per 1,000 results on Free; 2 total users, 1 monthly user, no ratings; leads with category slugs, a request delay and a hard max of 1000.
- [corent1robert/zapier-app-directory-developer-contacts](https://apify.com/corent1robert/zapier-app-directory-developer-contacts): "Export unique Zapier publishers with public emails from their websites. One vendor per row: inbox, phone, site, categories."; from `$1.40` per 1,000 unique zapier publisher on Free; 1 total user, 0 monthly users, no ratings; leads with publisher contact enrichment.
- [fanndev/automation-marketplace-scraper](https://apify.com/fanndev/automation-marketplace-scraper): "Scrape automation and AI agent marketplaces in one run: n8n workflow templates, the Zapier app directory, Make scenario templates, LangChain Hub prompts and the AutoGPT agent store."; from `$0.70` per 1,000 results on Free; 2 total users, 1 monthly user, no ratings; leads with multi-marketplace breadth.
- [intius/evp-zapier-app-directory-scraper](https://github.com/intius/evp-zapier-app-directory-scraper): quick-start kit with an n8n workflow that runs the `evpp/zapier-app-directory` Actor every morning and posts fresh dataset items to a webhook; free, 0 stars, 0 open issues; leads with Python, Node.js and MCP quick starts for that Actor.

## Applied

- Title: `Zapier App Directory Watch: n8n Workflow and GitHub Action`
- Repository: `benthepythondev00/zapier-app-directory-scraper-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/zapier-app-directory-scraper-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Zapier App Directory Scraper Apify Actor, keep unseen Zapier app cards for 30 days, send a digest to Slack and append normalized rows to Google Sheets, with JSON and CSV output.
- Description: Leads with the concrete output (9 flat fields per app: app_key, title, url, description, source, kind, index, input_url and source_url), both delivery paths (n8n and GitHub Action), 30-day app URL dedupe, Slack digest, Google Sheets rows, JSON and CSV output and dated Apify cost facts. The FAQ answers cost, dedupe, Zapier login, empty pages, category URLs, the non-paginating row cap, and how the package differs from the intius quick-start kit and the other Zapier directory Actors.
- Why: The only n8n workflow for a Zapier directory Actor is the intius kit built around evpp's Actor, which stops at a webhook and has no dedupe, Slack or Sheets step; no importable n8n workflow or GitHub Action exists for `benthepythondev/zapier-app-directory-scraper`. The Zapier directory Actors return rows only; none ships a schedule-ready workflow with cross-run dedupe, Slack and Sheets delivery. Our workflow calls the existing Actor at `$0.00005` start plus `$0.003` per saved row on Free (Store from `$2.40` per 1,000 results) and adds deterministic 30-day unseen-app alerts. The target repository name was free.

## Feature baseline

- Scheduled execution: baseline (6 of 6 rivals: the five Apify Actors support schedules and the intius kit runs its n8n workflow every morning); ours: yes, tested by `test_workflow_shape` and the Action cron example in README
- URL or category targeting: baseline (5 of 6 rivals: the five directory Actors accept directory, category, search or slug inputs); ours: yes for `searchUrls` on zapier.com plus `maxResults`, tested by `test_http_node_maps_inputs_to_actor`, `test_runner_build_input` and `test_cli_dry_run`
- Result cap per request: baseline (5 of 6 rivals: the five Actors expose a result cap); ours: yes for `maxResults` 1 to 1000 per URL, tested by `test_runner_build_input`
- Structured app rows (title, integration URL, description): baseline (5 of 6 rivals: the five directory Actors); ours: yes, tested by `test_committed_real_run_and_snapshot` and `test_runner_parse_apps`
- No Zapier login or cookie: baseline (6 of 6 rivals: all read public Zapier pages or the public directory); ours: yes, one Apify token only, checked by `test_docs_and_metadata`
- No LLM provider key: baseline (6 of 6 rivals); ours: yes, no LLM key or provider appears in the bundle, checked by `test_docs_and_metadata`
- Cross-run app URL dedupe: differentiator (0 of 6 rivals in an importable workflow); ours: yes, `zapier:<host><path>` for 30 days, tested by `test_code_node_harness` and `test_runner_apply_seen`
- Importable n8n workflow JSON written for this Actor: differentiator (0 of 6 rivals for this Actor; the intius kit targets evpp's Actor); ours: yes, tested by `test_workflow_shape` and `test_code_node_harness`
- GitHub Action with state file and release in the same package: differentiator (0 of 6 rivals); ours: yes, tested by `test_cli_against_mock_apify_endpoint_with_state` and published as tag `v1.0.0`
- Slack digest: differentiator (0 of 6 rivals; the intius kit posts raw rows to a webhook); ours: yes, configured in the workflow JSON and digest format tested by `test_code_node_harness` and `test_runner_format_digest`
- Google Sheets append: differentiator (0 of 6 rivals); ours: yes, configured in the workflow JSON and covered by `test_docs_and_metadata`
- JSON and CSV output from the CLI: differentiator (0 of 6 rivals); ours: yes, tested by `test_cli_against_mock_apify_endpoint_with_state`
- Categories, usage counts, vendor domains and trigger/action enrichment: differentiator (2 of 6 rivals: evpp and datascrapers return or enrich these fields); ours: missing, the current Actor exports card fields only (README states this plainly)
- Category slug input: differentiator (2 of 6 rivals: datascrapers and b2b_lead_generation take category slugs); ours: missing, the workflow takes public Zapier URLs instead
- Publisher email enrichment: differentiator (corent1robert); ours: missing, this package stays on directory app cards

## AI search (GEO/AEO)

- "Is there an n8n workflow for the Zapier App Directory Scraper Apify Actor?": answered by the README intro, the README FAQ "What does the workflow return?" and `workflows/zapier-app-directory-watch.json`.
- "How do I get alerts for new Zapier integrations?": answered by README "Duplicate prevention" and the workflow sticky notes.
- "Can I run the Zapier App Directory Scraper from GitHub Actions?": answered by README "GitHub Action" and `action.yml`.
- "How much does a Zapier app directory run cost on Apify?": answered by README "Cost and data source" with dated Free plan prices.
- "Does the Zapier directory scraper need a Zapier login or API key?": answered by README FAQ "Does it need a Zapier login or API key?".
- "Why do I get fewer apps than maxResults?": answered by README FAQ "Why do I see fewer apps than maxResults?".
- "How is this different from the intius evp-zapier-app-directory-scraper kit?": answered by README "Compared with other options" and the FAQ.

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
