"""Save one ARITH table of contents (read from dblp in a browser) as a raw file.

Run: python3 tools/import_dblp.py <ARITH number> <dblp key> <json file> [--partial]

The JSON file holds the list that tools/fetch_dblp.js returns. The result
goes to data/raw/dblp-<key>.json with the source, the link and the date.
--partial marks the list as incomplete (for example when dblp misses papers).
"""
import datetime
import json
import pathlib
import sys

from arith_lib import RAW, write_json


def main():
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    n, key, src = int(sys.argv[1]), sys.argv[2], pathlib.Path(sys.argv[3])
    papers = json.loads(src.read_text(encoding="utf-8"))
    raw = {"n": n, "source": "dblp", "url": f"https://dblp.org/db/conf/arith/{key}.html",
           "fetched": datetime.date.today().isoformat(), "complete": "--partial" not in sys.argv,
           "papers": papers}
    out = RAW / f"dblp-{key}.json"
    write_json(out, raw)
    with_authors = sum(1 for p in papers if p.get("authors"))
    print(f"{out.name}: {len(papers)} records, {with_authors} with authors")


if __name__ == "__main__":
    main()
