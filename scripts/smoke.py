"""Verify a running GhostCheck deployment from a judge's perspective."""

import argparse
import json
from urllib.request import Request, urlopen


def fetch(base, path, data=None, timeout=15):
    body = None if data is None else json.dumps(data).encode()
    headers = {} if body is None else {"Content-Type": "application/json"}
    request = Request(base + path, data=body, headers=headers)
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode()


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app_url", help="Base URL of a running GhostCheck app")
    parser.add_argument("--live-url", help="A public HTML page to audit")
    args = parser.parse_args()
    base = args.app_url.rstrip("/")

    health = json.loads(fetch(base, "/health", timeout=75))
    require(health.get("status") == "ok", "Health check failed.")
    home = fetch(base, "/")
    require("GhostCheck" in home and 'id="audit-form"' in home, "Audit interface is missing.")
    require('"/api/audit"' in fetch(base, "/app.js"), "Browser audit code is missing.")
    require(".finding" in fetch(base, "/styles.css"), "Report stylesheet is missing.")

    sample = json.loads(fetch(base, "/api/example"))
    require(sample.get("example") is True, "Example report is missing.")
    require(sample.get("counts") == {"checked": 8, "issues": 3, "warnings": 2, "healthy": 3},
            "Example counts differ from the expected Moonfall report.")
    require(any(row.get("code") == 404 for row in sample["checks"]), "Example 404 evidence is missing.")
    print("Health, dashboard assets and Moonfall report verified.")

    if args.live_url:
        result = json.loads(fetch(base, "/api/audit", {"url": args.live_url}, timeout=70))
        require(result.get("example") is False, "Expected a live report.")
        require(any(row.get("kind") == "Title" for row in result["checks"]), "Title check is missing.")
        print(f"Live audit verified for {result['finalUrl']} ({result['counts']['checked']} checks).")


if __name__ == "__main__":
    main()
