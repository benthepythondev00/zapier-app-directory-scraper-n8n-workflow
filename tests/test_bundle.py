#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "zapier-app-directory-watch.json"
ACTOR_URL = "https://apify.com/benthepythondev/zapier-app-directory-scraper"
RUNNER_PATH = ROOT / "scripts" / "run_zapier_apps.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_zapier_apps", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()

    def test_workflow_shape(self):
        self.assertEqual(
            self.workflow["name"],
            "Send new Zapier app directory alerts to Slack and Sheets",
        )
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        expected = {
            "Daily schedule",
            "Set watch settings",
            "Run Zapier App Directory Scraper",
            "Keep only new apps and build digest",
            "Send Slack digest",
            "Split app rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(
            self.workflow["connections"]["Daily schedule"]["main"][0][0]["node"],
            "Set watch settings",
        )
        self.assertEqual(
            self.workflow["connections"]["Set watch settings"]["main"][0][0]["node"],
            "Run Zapier App Directory Scraper",
        )
        self.assertEqual(
            self.workflow["connections"]["Run Zapier App Directory Scraper"]["main"][0][0]["node"],
            "Keep only new apps and build digest",
        )
        targets = [
            row["node"]
            for row in self.workflow["connections"]["Keep only new apps and build digest"]["main"][0]
        ]
        self.assertEqual(targets, ["Send Slack digest", "Split app rows"])
        self.assertEqual(
            self.workflow["connections"]["Split app rows"]["main"][0][0]["node"],
            "Append to Google Sheets",
        )

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 4)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set watch settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "searchUrls": "string",
            "maxResults": "number",
            "dedupeDays": "number",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Zapier App Directory Scraper"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/actors/benthepythondev~zapier-app-directory-scraper/run-sync-get-dataset-items",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify("))
        for field in ("searchUrls", "maxResults"):
            self.assertIn(field, body)

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_input(self):
        payload = self.runner.build_input(
            search_urls=(
                "https://zapier.com/apps\n"
                "https://zapier.com/apps/productivity, https://zapier.com/apps\n"
                "https://zapier.com/apps/sales"
            ),
            max_results=25,
        )
        self.assertEqual(
            payload["searchUrls"],
            [
                "https://zapier.com/apps",
                "https://zapier.com/apps/productivity",
                "https://zapier.com/apps/sales",
            ],
        )
        self.assertEqual(payload["maxResults"], 25)
        self.assertEqual(
            self.runner.build_input(search_urls="", max_results=10),
            {"searchUrls": ["https://zapier.com/apps"], "maxResults": 10},
        )
        for bad in (
            {"search_urls": "https://example.com/apps", "max_results": 10},
            {"search_urls": "ftp://zapier.com/apps", "max_results": 10},
            {"search_urls": "https://zapier.com/apps", "max_results": 0},
            {"search_urls": "https://zapier.com/apps", "max_results": 1001},
            {"search_urls": ",".join(f"https://zapier.com/apps/c{i}" for i in range(21)), "max_results": 10},
        ):
            with self.assertRaises(ValueError):
                self.runner.build_input(**bad)

    def test_runner_parse_apps(self):
        rows = [
            {
                "source": "zapier-app-directory-scraper",
                "kind": "integrations",
                "index": 1,
                "title": "Google Sheets",
                "url": "https://zapier.com/apps/google-sheets/integrations",
                "description": "  Create, edit,  and share spreadsheets. ",
                "input_url": "https://zapier.com/apps",
                "source_url": "https://zapier.com/apps",
            },
            {"status": "no_results"},
            {"title": "No URL", "url": ""},
            {
                "title": "Gmail",
                "url": "https://www.zapier.com/apps/gmail/integrations/",
                "description": None,
                "index": "2",
            },
            {
                "title": "Google Sheets",
                "url": "https://www.zapier.com/apps/google-sheets/integrations/",
            },
        ]
        apps = self.runner.parse_apps(rows)
        self.assertEqual([app["title"] for app in apps], ["Google Sheets", "Gmail"])
        self.assertEqual(apps[0]["app_key"], "zapier:zapier.com/apps/google-sheets/integrations")
        self.assertEqual(apps[0]["description"], "Create, edit, and share spreadsheets.")
        self.assertEqual(apps[1]["app_key"], "zapier:zapier.com/apps/gmail/integrations")
        self.assertEqual(apps[1]["source"], "zapier-app-directory-scraper")
        self.assertEqual(apps[1]["kind"], "integrations")
        self.assertEqual(apps[1]["index"], 2)
        self.assertEqual(apps[1]["description"], "")
        wrapped = self.runner.parse_apps({"data": [rows[0]]})
        self.assertEqual(len(wrapped), 1)
        self.assertEqual(self.runner.parse_apps({"status": "no_results"}), [])
        self.assertEqual(self.runner.parse_apps("unexpected"), [])

    def test_runner_apply_seen(self):
        apps = [
            {"app_key": "zapier:zapier.com/apps/a/integrations", "title": "A"},
            {"app_key": "zapier:zapier.com/apps/b/integrations", "title": "B"},
        ]
        now = 1_800_000_000.0
        state = {"zapier:zapier.com/apps/a/integrations": now - 5 * 86400, "stale": now - 40 * 86400}
        fresh, updated = self.runner.apply_seen(apps, state, dedupe_days=30, now=now)
        self.assertEqual([app["title"] for app in fresh], ["B"])
        self.assertIn("zapier:zapier.com/apps/a/integrations", updated)
        self.assertIn("zapier:zapier.com/apps/b/integrations", updated)
        self.assertNotIn("stale", updated)
        fresh, updated = self.runner.apply_seen(apps, state, dedupe_days=7, now=now)
        self.assertEqual([app["title"] for app in fresh], ["B"])
        fresh, updated = self.runner.apply_seen(apps, state, dedupe_days=2, now=now)
        self.assertEqual([app["title"] for app in fresh], ["A", "B"])
        same, same_state = self.runner.apply_seen(apps, state, only_new=False, now=now)
        self.assertEqual(same, apps)
        self.assertIs(same_state, state)

    def test_runner_format_digest(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        apps = self.runner.parse_apps(rows)
        self.assertEqual(len(apps), 5)
        digest = self.runner.format_digest(apps)
        self.assertIn("Zapier app directory: 5 new integrations", digest)
        self.assertIn("Google Sheets", digest)
        self.assertIn("https://zapier.com/apps/google-sheets/integrations", digest)
        self.assertIn("Create, edit, and share spreadsheets", digest)
        self.assertIn(ACTOR_URL, digest)
        single = self.runner.format_digest([apps[0]])
        self.assertIn("Zapier app directory: 1 new integration", single)
        self.assertIn("Zapier app directory: 0 new apps", self.runner.format_digest([]))

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--search-urls",
                "https://zapier.com/apps, https://zapier.com/apps/productivity",
                "--max-results", "15",
                "--only-new",
                "--dedupe-days", "14",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(
            data["input"]["searchUrls"],
            ["https://zapier.com/apps", "https://zapier.com/apps/productivity"],
        )
        self.assertEqual(data["input"]["maxResults"], 15)
        self.assertTrue(data["filters"]["onlyNew"])
        self.assertEqual(data["filters"]["dedupeDays"], 14)

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint_with_state(self):
        captured = {}
        rows = json.loads((ROOT / "examples" / "raw-run.json").read_text(encoding="utf-8"))

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                captured["path"] = self.path
                captured["auth"] = self.headers.get("Authorization")
                captured["probe"] = self.headers.get("X-IE-Probe")
                captured["body"] = json.loads(self.rfile.read(length).decode("utf-8"))
                payload = json.dumps(rows).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out_path = pathlib.Path(tmp) / "apps.json"
                csv_path = pathlib.Path(tmp) / "apps.csv"
                state_path = pathlib.Path(tmp) / "seen.json"
                gh_path = pathlib.Path(tmp) / "github-output.txt"
                env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
                cmd = [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                    "--search-urls", "https://zapier.com/apps",
                    "--max-results", "5",
                    "--only-new",
                    "--state-path", str(state_path),
                    "--output", str(out_path),
                    "--csv-output", str(csv_path),
                    "--github-output", str(gh_path),
                    "--probe",
                ]
                proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=60, env=env)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(captured["auth"], "Bearer test-token")
                self.assertEqual(captured["probe"], "1")
                self.assertIn("timeout=300", captured["path"])
                self.assertEqual(captured["body"]["searchUrls"], ["https://zapier.com/apps"])
                self.assertEqual(captured["body"]["maxResults"], 5)
                written = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(written), 5)
                self.assertEqual(written[0]["title"], "Google Sheets")
                self.assertEqual(written[0]["app_key"], "zapier:zapier.com/apps/google-sheets/integrations")
                self.assertEqual(written[4]["title"], "Google Drive")
                with csv_path.open(encoding="utf-8", newline="") as handle:
                    csv_rows = list(csv.DictReader(handle))
                self.assertEqual(len(csv_rows), 5)
                self.assertEqual(csv_rows[0]["title"], "Google Sheets")
                state = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(len(state), 5)
                gh_text = gh_path.read_text(encoding="utf-8")
                self.assertIn("count=5", gh_text)
                self.assertIn("output_path=", gh_text)
                self.assertIn("csv_path=", gh_text)
                self.assertIn("ZAPIER_EOF", gh_text)

                proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=60, env=env)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                written = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(written, [])
                with csv_path.open(encoding="utf-8", newline="") as handle:
                    self.assertEqual(list(csv.DictReader(handle)), [])
                self.assertIn("Zapier app directory: 0 new apps", proc.stdout)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_reports_http_failure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":{"message":"actor failed"}}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            proc = subprocess.run(
                [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("HTTP 500", proc.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        raw = json.loads((ROOT / "examples" / "raw-run.json").read_text(encoding="utf-8"))
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(raw), 5)
        self.assertEqual(raw[0]["title"], "Google Sheets")
        self.assertGreaterEqual(len(rows), 1)
        required = {"app_key", "title", "url", "description", "source", "kind", "index", "input_url", "source_url"}
        for row in rows:
            self.assertTrue(required.issubset(row), required - set(row))
            self.assertNotEqual(row.get("status"), "no_results")
            self.assertTrue(row["url"].startswith("https://zapier.com/apps/"))
        self.assertEqual(rows[0]["title"], "Google Sheets")
        self.assertEqual(rows[0]["app_key"], "zapier:zapier.com/apps/google-sheets/integrations")
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/zapier-app-directory-scraper")
        self.assertEqual(snapshot["actor_id"], "D6fhv4a0MTiJwxcTH")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        self.assertEqual(snapshot["pricing_model"], "PAY_PER_EVENT")
        prices = {event["event"]: event["price_usd"] for event in snapshot["pricing_events"]}
        self.assertIn("apify-default-dataset-item", prices)
        self.assertGreater(prices["apify-default-dataset-item"], 0)

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("n8n", readme)
        self.assertIn(ACTOR_URL, readme)
        self.assertIn("Import from File", readme)
        self.assertIn("Authorization: Bearer", readme)
        self.assertIn("GitHub Action", readme)
        self.assertIn("FAQ", readme)
        self.assertIn("not affiliated with or endorsed by Zapier", readme)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("n8n", llms)
        self.assertIn(ACTOR_URL, llms)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("using: composite", action)
        self.assertIn("apify_token", action)
        self.assertIn("github.action_path", action)
        self.assertIn("output_path", action)
        listing = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for heading in ("# Listing research:", "## Search terms", "## Rivals", "## Applied", "## Feature baseline", "## AI search"):
            self.assertIn(heading, listing)
        launch = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for heading in ("# Launch week:", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(heading, launch)
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com", "lemonsqueezy", "apify_api_"):
                self.assertNotIn(bad, text.lower(), f"{bad} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
