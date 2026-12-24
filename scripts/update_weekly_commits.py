#!/usr/bin/env python3
"""Update the profile's rolling seven-day GitHub contribution badge."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LOGIN = os.environ.get("GITHUB_LOGIN", "MickeyUI")
TOKEN = os.environ.get("GITHUB_TOKEN")
OUTPUT = Path("assets/weekly-commits.json")

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
    }
  }
}
"""


def main() -> int:
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is missing. Run this from the GitHub Actions workflow.")

    now = datetime.now(timezone.utc)
    start = now - timedelta(days=7)
    payload = {
        "query": QUERY,
        "variables": {
            "login": LOGIN,
            "from": start.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "to": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
        },
    }
    request = Request(
        "https://api.github.com/graphql",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "MickeyUI-profile-readme",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"GitHub GraphQL request failed: {exc}") from exc

    if result.get("errors"):
        raise RuntimeError("GitHub GraphQL returned errors: " + json.dumps(result["errors"]))

    user = result.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user '{LOGIN}' was not found or is not accessible.")

    total = user["contributionsCollection"]["totalCommitContributions"]
    badge = {
        "schemaVersion": 1,
        "label": "commits / 7 days",
        "message": str(total),
        "color": "4D94FF",
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(badge, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {OUTPUT}: {total} contributions from {start:%Y-%m-%d} to {now:%Y-%m-%d} UTC")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"::error::{error}", file=sys.stderr)
        raise SystemExit(1)
