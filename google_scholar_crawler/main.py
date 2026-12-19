"""Read the total citation count from the public Google Scholar profile."""
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def fetch_total(author_id):
    url = "https://scholar.google.com/citations?" + urlencode({"user": author_id, "hl": "en"})
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                html = response.read().decode("utf-8", errors="replace")
            table = re.search(r'<table\b[^>]*id=[\'"]gsc_rsb_st[\'"][^>]*>(.*?)</table>', html, re.S)
            count = re.search(r'<td\b[^>]*class=[\'"]gsc_rsb_std[\'"][^>]*>\s*([0-9,]+)\s*</td>', table.group(1) if table else "")
            if not count:
                raise ValueError("Google Scholar did not return its citation summary table")
            return int(count.group(1).replace(",", ""))
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5)


def main():
    author_id = os.environ["GOOGLE_SCHOLAR_ID"]
    total = fetch_total(author_id)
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
