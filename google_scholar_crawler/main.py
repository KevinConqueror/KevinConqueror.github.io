import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from scholarly import scholarly


def scholar_id():
    value = os.getenv("GOOGLE_SCHOLAR_ID", "").strip()
    if not value:
        config = Path(__file__).resolve().parents[1] / "_config.yml"
        match = re.search(r"""(?m)^[ \t]*googlescholar[ \t]*:[ \t]*["']?([^"'\s#]+)""",
                          config.read_text(encoding="utf-8"))
        value = match.group(1) if match else ""
    if "://" in value:
        value = parse_qs(urlsplit(value).query).get("user", [""])[0]
    if not re.fullmatch(r"[A-Za-z0-9_-]{12}", value):
        raise ValueError("Check GOOGLE_SCHOLAR_ID or googlescholar in _config.yml")
    return value


def main():
    user = scholar_id()
    for attempt in range(2):
        try:
            author = scholarly.search_author_id(user)
            scholarly.fill(author, sections=["indices", "counts", "publications"])
            break
        except AttributeError as exc:
            if "NoneType" not in str(exc) or "'text'" not in str(exc):
                raise
            if attempt:
                print("::warning::Scholar page missing expected fields after retry. "
                      "Check the ID and public profile visibility. Google may have "
                      "blocked the request or changed its markup. Keeping previous data.")
                return
            time.sleep(15)

    author["updated"] = str(datetime.now())
    author["publications"] = {p["author_pub_id"]: p for p in author["publications"]}
    badge = {"schemaVersion": 1, "label": "citations", "message": str(author["citedby"])}
    results = Path("results")
    results.mkdir(exist_ok=True)
    for filename, data in [("gs_data.json", author), ("gs_data_shieldsio.json", badge)]:
        (results / filename).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print("updated=true", file=output)


if __name__ == "__main__":
    main()
