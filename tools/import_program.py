"""Save talks from the printed programmes of ARITH that are NOT in the proceedings.

Run: python3 tools/import_program.py data/program-talks.txt data/session-chairs.txt

Why: since about 2017 an ARITH programme has more than the papers of its
proceedings: keynote talks, invited talks, talks about journal papers,
panels and demos. The proceedings (and so dblp) do not list them.

The list file has one talk per line, fields separated by "|":

    n | year | kind | title | Name One;Name Two | link to the programme

kind is one of: keynote, invited, journal, panel, demo, or session (a session
of the programme; the people are its chairs, role "chair").
A role in square brackets after a name says what the person did, when it is
not simply "speaker": "Eric M. Schwarz [moderator]" (led the panel).
Lines starting with "#" are comments.

Each speaker is matched to a person already in the atlas:
1. the same full name as a dblp author of ARITH papers, or
2. the same surname and a compatible first name ("Sam" / "Samuel",
   "Christoph" / "Christoph Quirin") when exactly one such person exists.
Otherwise the speaker stays a new person known by name only.
The result goes to data/raw/program-arith<year>.json, one file per symposium.
"""
import collections
import json
import sys

from arith_lib import DATA, RAW, ROLE_KINDS, TALK_KINDS, display_name, fold, load_yaml, name_parts, raw_files, write_json


def kept_pid():
    """dblp pid -> the pid that people.yaml keeps when several profiles are one person."""
    keep = {}
    for d in load_yaml(DATA / "people.yaml", {}).get("same") or []:
        ids = [i[5:] for i in d.get("ids", []) if i.startswith("dblp:")]
        for i in ids:
            keep[i] = ids[0]
    return keep


def known_people():
    """All dblp authors of ARITH papers: folded full name -> pids, and surname -> [(given, pid)].

    Profiles that people.yaml merges into one person count as one pid,
    so "Fredrik Johansson" (two dblp profiles, one person) still matches.
    """
    keep = kept_pid()
    full, by_sur = collections.defaultdict(set), collections.defaultdict(set)
    for path in raw_files():
        if path.name.startswith("program-"):
            continue
        for p in json.loads(path.read_text(encoding="utf-8"))["papers"]:
            for a in p.get("authors", []):
                if not a.get("pid"):
                    continue
                pid = keep.get(a["pid"], a["pid"])
                full[fold(display_name(a["name"]))].add(pid)
                given, sur = name_parts(a["name"])
                by_sur[sur].add((tuple(given), pid))
    return full, by_sur


def first_names_match(g1, g2):
    """'sam' ~ 'samuel', 'christoph' ~ 'christoph quirin', 'e jason' ~ 'jason'."""
    a = [w for w in g1 if len(w) > 1]
    b = [w for w in g2 if len(w) > 1]
    if not a or not b:
        return False
    return a[0].startswith(b[0]) or b[0].startswith(a[0]) or a[0] in b or b[0] in a


def match(name, full, by_sur):
    key = fold(display_name(name))
    if len(full.get(key, ())) == 1:
        return next(iter(full[key])), "same full name"
    given, sur = name_parts(name)
    pids = {pid for g, pid in by_sur.get(sur, ()) if first_names_match(list(g), given)}
    if len(pids) == 1:
        return pids.pop(), "same surname, compatible first name"
    return "", "new person (name only)"


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    full, by_sur = known_people()
    talks = collections.defaultdict(list)
    lines = [x for f in sys.argv[1:] for x in open(f, encoding="utf-8")]
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        n, year, kind, title, names, link = [x.strip() for x in line.split("|")]
        if kind not in TALK_KINDS + ROLE_KINDS:
            raise SystemExit(f"unknown kind '{kind}' in: {line}")
        authors = []
        for name in [x.strip() for x in names.split(";") if x.strip()]:
            role = ""
            if name.endswith("]") and "[" in name:
                name, role = name[:-1].split("[", 1)
                name, role = name.strip(), role.strip()
            if kind == "session" and not role:
                role = "chair"
            pid, how = match(name, full, by_sur)
            authors.append({"name": name, "pid": pid, "matched": how, **({"role": role} if role else {})})
            print(f"ARITH {n}: {name:32} -> {pid or '-':24} ({how})")
        talks[(int(n), int(year), link)].append({"title": title, "kind": kind, "pages": "", "doi": "",
                                                 "url": link, "authors": authors})
    by_n = collections.defaultdict(list)
    for (n, year, link), items in talks.items():
        by_n[(n, year)].append((link, items))
    for (n, year), parts in sorted(by_n.items()):
        papers = [p for _, items in parts for p in items]
        write_json(RAW / f"program-arith{year}.json",
                   {"n": n, "source": "programme", "url": parts[0][0], "fetched": "2026-11-26",
                    "complete": True,
                    "note": "Talks of the printed programme that are not papers of the proceedings, "
                            "and the chairs of its sessions.",
                    "papers": papers})
    print(sum(len(v) for v in talks.values()), "talks")


if __name__ == "__main__":
    main()
