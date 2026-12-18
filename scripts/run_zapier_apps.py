#!/usr/bin/env python3
"""Run the Zapier App Directory Scraper Apify Actor and save app rows plus a digest.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~zapier-app-directory-scraper/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/zapier-app-directory-scraper"
SOURCE = "zapier-app-directory-scraper"
DEFAULT_URLS = ["https://zapier.com/apps"]
MAX_RESULTS_LIMIT = 1000
MAX_URLS = 20
CSV_FIELDS = (
    "app_key",
    "title",
    "url",
    "description",
    "source",
    "kind",
    "index",
    "input_url",
    "source_url",
)


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def clean(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def split_urls(value: object) -> list[str]:
    if isinstance(value, (list, tuple)):
        parts = [str(item).strip() for item in value]
    else:
        parts = [part.strip() for part in re.split(r"[\r\n,]+", str(value or ""))]
    urls: list[str] = []
    for part in parts:
        if part and part not in urls:
            urls.append(part)
    if len(urls) > MAX_URLS:
        raise ValueError(f"search_urls accept at most {MAX_URLS} URLs")
    return urls


def validate_url(value: str) -> str:
    parsed = urllib.parse.urlsplit(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or not (host == "zapier.com" or host.endswith(".zapier.com")):
        raise ValueError(f"search URL must be on zapier.com, got {value!r}")
    return value


def build_input(*, search_urls: object = "", max_results: int = 25) -> dict:
    try:
        limit = int(max_results)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_results must be an integer between 1 and 1000") from exc
    if not 1 <= limit <= MAX_RESULTS_LIMIT:
        raise ValueError("max_results must be between 1 and 1000")
    urls = [validate_url(url) for url in split_urls(search_urls)]
    if not urls:
        urls = list(DEFAULT_URLS)
    return {"searchUrls": urls, "maxResults": limit}


def app_key(url: str) -> str:
    parsed = urllib.parse.urlsplit(clean(url))
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path.rstrip("/").lower()
    if host:
        return f"zapier:{host}{path}"
    return "zapier:" + clean(url).split("?")[0].split("#")[0].rstrip("/").lower()


def normalize_row(row: object) -> dict | None:
    if not isinstance(row, dict) or row.get("status") == "no_results":
        return None
    title = clean(row.get("title"))
    url = clean(row.get("url"))
    if not title or not url:
        return None
    index = row.get("index")
    try:
        index = int(index) if index is not None and str(index).strip() != "" else None
    except (TypeError, ValueError):
        index = None
    return {
        "app_key": app_key(url),
        "title": title,
        "url": url,
        "description": clean(row.get("description")),
        "source": clean(row.get("source")) or SOURCE,
        "kind": clean(row.get("kind")) or "integrations",
        "index": index,
        "input_url": clean(row.get("input_url")),
        "source_url": clean(row.get("source_url")),
    }


def parse_apps(response: object) -> list[dict]:
    """Accept the dataset JSON array, a single item, or a wrapped data object."""
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []
    apps: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        item = normalize_row(row)
        if not item or item["app_key"] in seen:
            continue
        seen.add(item["app_key"])
        apps.append(item)
    return apps


def apply_seen(
    apps: list[dict],
    state: dict,
    *,
    dedupe_days: int = 30,
    only_new: bool = True,
    now: float | None = None,
) -> tuple[list[dict], dict]:
    if not only_new:
        return apps, state
    stamp = time.time() if now is None else now
    cutoff = stamp - dedupe_days * 24 * 60 * 60
    pruned = {
        key: value
        for key, value in (state or {}).items()
        if isinstance(value, (int, float)) and value >= cutoff
    }
    fresh = [item for item in apps if item.get("app_key") not in pruned]
    for item in fresh:
        pruned[item["app_key"]] = stamp
    return fresh, pruned


def format_digest(apps: list[dict]) -> str:
    if not apps:
        return "Zapier app directory: 0 new apps"
    blocks: list[str] = []
    for index, app in enumerate(apps, start=1):
        block = f"{index}. {app.get('title') or 'Untitled app'}\n{app.get('url') or ''}"
        description = clean(app.get("description"))
        if description:
            block += f"\n{description[:240]}"
        blocks.append(block)
    count = len(apps)
    word = "integration" if count == 1 else "integrations"
    return (
        f"Zapier app directory: {count} new {word}\n\n"
        + "\n\n".join(blocks)
        + f"\n\nPowered by {ACTOR_URL}"
    )


def request_apps(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "zapier-app-directory-scraper-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<ZAPIER_EOF\n{value}\nZAPIER_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def _load_state(path: pathlib.Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_atomic(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def write_csv(path: pathlib.Path, apps: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in apps:
            writer.writerow(row)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Zapier App Directory Scraper Actor and save app rows.")
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("ZAPIER_APIFY_TOKEN"))
    parser.add_argument("--search-urls", default=os.environ.get("ZAPIER_SEARCH_URLS", ""))
    parser.add_argument("--max-results", type=int, default=env_int("ZAPIER_MAX_RESULTS", 25))
    parser.add_argument(
        "--only-new",
        action="store_true",
        default=env_bool("ZAPIER_ONLY_NEW", False),
        help="Drop app keys already recorded in --state-path within --dedupe-days",
    )
    parser.add_argument("--state-path", default=os.environ.get("ZAPIER_STATE_PATH", "zapier-apps-seen.json"))
    parser.add_argument("--dedupe-days", type=int, default=env_int("ZAPIER_DEDUPE_DAYS", 30))
    parser.add_argument("--output", default=os.environ.get("ZAPIER_OUTPUT_PATH", "zapier-apps.json"))
    parser.add_argument("--csv-output", default=os.environ.get("ZAPIER_CSV_PATH", "zapier-apps.csv"))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("ZAPIER_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--timeout", type=int, default=env_int("ZAPIER_TIMEOUT", 300))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and exit without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(search_urls=args.search_urls, max_results=args.max_results)
        if args.dedupe_days < 1:
            raise ValueError("dedupe_days must be at least 1")
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(
            json.dumps(
                {
                    "endpoint": args.endpoint,
                    "input": payload,
                    "filters": {
                        "onlyNew": bool(args.only_new),
                        "dedupeDays": args.dedupe_days,
                    },
                },
                indent=2,
            )
        )
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    try:
        response = request_apps(args.endpoint, payload, args.token, probe=args.probe, timeout=args.timeout)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    apps = parse_apps(response)
    state_path = pathlib.Path(args.state_path)
    new_state = None
    if args.only_new:
        state = _load_state(state_path)
        apps, new_state = apply_seen(apps, state, dedupe_days=args.dedupe_days, only_new=True)

    digest = format_digest(apps)
    output_path = pathlib.Path(args.output)
    _write_atomic(output_path, json.dumps(apps, indent=2, ensure_ascii=False) + "\n")

    csv_path = pathlib.Path(args.csv_output)
    write_csv(csv_path, apps)

    if new_state is not None:
        _write_atomic(state_path, json.dumps(new_state, indent=2, sort_keys=True) + "\n")

    print(digest)
    print(f"\nSaved {len(apps)} app rows to {output_path} and {csv_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {
                "count": str(len(apps)),
                "digest": digest,
                "output_path": str(output_path),
                "csv_path": str(csv_path),
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
