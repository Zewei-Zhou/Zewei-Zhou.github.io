"""Publish a validated Google Scholar total without storing the API response."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo


LOCAL = ZoneInfo("America/Los_Angeles")


def already_updated(previous, author_id, now):
    try:
        stamp = datetime.fromisoformat(previous["updated"].replace("Z", "+00:00"))
        return (previous["scholar_id"] == author_id
                and type(previous["citedby"]) is int and previous["citedby"] >= 0
                and stamp.astimezone(LOCAL).date() == now.astimezone(LOCAL).date())
    except (KeyError, ValueError, TypeError, AttributeError):
        return False


def fetch_total(author_id, key):
    if not key:
        raise ValueError("Missing SERPAPI_API_KEY")
    query = urlencode({"engine": "google_scholar_author", "author_id": author_id,
                       "hl": "en", "no_cache": "true", "api_key": key})
    try:
        with urlopen("https://serpapi.com/search.json?" + query, timeout=60) as response:
            data = json.load(response)
        if (data["search_metadata"]["status"] != "Success"
                or data["search_parameters"]["author_id"] != author_id):
            raise ValueError
        total = data["cited_by"]["table"][0]["citations"]["all"]
        if type(total) is not int or total < 0:
            raise ValueError
        return total
    except HTTPError as exc:
        raise RuntimeError(f"SerpApi HTTP {exc.code}") from None
    except Exception as exc:
        # Never print request URLs or response bodies: they may contain the key.
        raise RuntimeError(f"SerpApi query or validation failed ({type(exc).__name__})") from None


def main():
    author_id = os.environ["GOOGLE_SCHOLAR_ID"]
    previous = Path("results/previous.json")
    event = os.getenv("GITHUB_EVENT_NAME")
    now = datetime.now(LOCAL)
    # A delayed evening retry must not become tomorrow's first query.
    if event == "schedule" and now.hour < 8:
        print("Before 08:00 in Los Angeles. Skipping delayed run.")
        return
    if event in ("schedule", "push") and previous.exists():
        if already_updated(json.loads(previous.read_text()), author_id, now):
            print("Already updated today in Los Angeles. Skipping query.")
            return
    try:
        total = fetch_total(author_id, os.getenv("SERPAPI_API_KEY", "").strip())
    except (ValueError, RuntimeError) as exc:
        if os.getenv("RETRY_LATER") == "true":
            print(f"::warning::{exc}. Keeping previous data until the next scheduled run.")
            return
        raise SystemExit(str(exc)) from None

    data = {"scholar_id": author_id, "citedby": total,
            "updated": datetime.now(timezone.utc).isoformat(), "publications": {}}
    output = Path("results")
    output.mkdir(exist_ok=True)
    (output / "gs_data.json").write_text(json.dumps(data, indent=2) + "\n")
    badge = {"schemaVersion": 1, "label": "citations", "message": str(total)}
    (output / "gs_data_shieldsio.json").write_text(json.dumps(badge, indent=2) + "\n")
    print(f"Google Scholar citations: {total}", flush=True)


if __name__ == "__main__":
    main()
