"""Check the data of the ARITH authors atlas. Exit code 0 = all good.

What is checked:
1. data/symposia.yaml: every symposium has a number, a year and a dblp key;
   numbers go 1, 2, 3... without gaps; years grow.
2. data/raw/*.json: every file names its symposium, source and fetch date;
   every paper has a title, a known kind (paper, front or a talk kind) and
   a list of authors with names.
3. data/people.yaml: every decision has a confidence (high, medium, low)
   and evidence in words; ids in decisions exist in the raw data.

Run: python3 tools/check_arith.py
"""
import sys

from arith_lib import CONFIDENCE, DATA, KINDS, load_raw, load_yaml, person_key, raw_files, symposia


def main():
    errors, warnings = [], []
    syms = symposia()
    for k, s in enumerate(syms, start=1):
        for field in ("n", "year", "place", "dblp", "checked"):
            if field not in s:
                errors.append(f"symposia.yaml: ARITH {s.get('n', '?')} has no '{field}'")
        if s.get("n") != k:
            errors.append(f"symposia.yaml: expected ARITH {k}, found {s.get('n')}")
        if k > 1 and s.get("year", 0) <= syms[k - 2].get("year", 0):
            errors.append(f"symposia.yaml: year of ARITH {k} is not after ARITH {k - 1}")
    numbers = {s["n"] for s in syms if "n" in s}

    known = set()
    for path in raw_files():
        try:
            raw = load_raw(path)
        except ValueError as e:
            errors.append(f"{path.name}: not valid JSON ({e})")
            continue
        for field in ("n", "source", "fetched", "papers"):
            if field not in raw:
                errors.append(f"{path.name}: missing '{field}'")
        if raw.get("n") not in numbers:
            errors.append(f"{path.name}: symposium {raw.get('n')} is not in symposia.yaml")
        for i, p in enumerate(raw.get("papers", [])):
            if not str(p.get("title", "")).strip():
                errors.append(f"{path.name}: paper {i} has no title")
            if p.get("kind", "paper") not in KINDS:
                errors.append(f"{path.name}: paper {i} has unknown kind '{p.get('kind')}'")
            if not isinstance(p.get("authors"), list):
                errors.append(f"{path.name}: paper {i} has no author list")
                continue
            for a in p["authors"]:
                if not str(a.get("name", "")).strip():
                    errors.append(f"{path.name}: paper {i} has an author without a name")
                else:
                    known.add(person_key(a))

    decisions = load_yaml(DATA / "people.yaml", {})
    for kind in ("same", "different", "split", "info"):
        for d in decisions.get(kind) or []:
            where = f"people.yaml {kind}: {d.get('ids') or d.get('id')}"
            if kind != "info":
                if d.get("confidence") not in CONFIDENCE:
                    errors.append(f"{where}: confidence must be one of {', '.join(CONFIDENCE)}")
                if not str(d.get("evidence", "")).strip():
                    errors.append(f"{where}: evidence is empty; say what was checked")
            if kind in ("same", "different") and len(d.get("ids") or []) < 2:
                errors.append(f"{where}: needs at least two ids")
            if kind == "split" and not (d.get("new_id") and d.get("papers")):
                errors.append(f"{where}: split needs new_id and papers")
            for pid in d.get("ids") or [d.get("id")]:
                if pid and known and pid not in known:
                    warnings.append(f"{where}: id {pid} is not in the raw data (yet)")

    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("error:", e)
    if errors:
        sys.exit(1)
    print(f"ARITH atlas data OK: {len(syms)} symposia, {len(raw_files())} raw files, {len(known)} author records")


if __name__ == "__main__":
    main()
