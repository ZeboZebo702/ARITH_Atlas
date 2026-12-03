"""Build the ARITH authors atlas from the raw tables of contents.

Input:  data/symposia.yaml, data/raw/*.json, data/people.yaml, data/layout.json
Output: docs/atlas.js        data for the viewer (window.ATLAS = {...}), the shared page docs/index.html
        docs/exchange.json   the same data in the shared format of all conference atlases
                             (CONFERENCE-ATLAS.md); the combined atlas Atlas_Science reads it
        data/authors.csv     one line per person: name, papers, co-authors...
        data/papers.csv      one line per paper: symposium, year, title, authors
        data/stats.json      totals (authors, papers, groups...)
        data/name-review.md  look-alike names that a human should check (a working list: kept out of git)

Papers and talks: most items are papers of the proceedings. Since about 2017
the programmes also have keynotes, invited talks, talks about journal papers,
panels and demos that are not in the proceedings (data/raw/program-*.json).
They are kept, marked with their kind, but all numbers about papers, co-author
links and groups use the proceedings papers only. A panel never makes
co-authors: sitting on one stage is not writing together. The programmes also
name the chair of every session (kind "session"): kept as a role, no link.

Run:  python3 tools/build_arith.py            (keeps old positions)
      python3 tools/build_arith.py --layout   (new positions; needs networkx)

How a person is found (in simple words):
1. dblp gives every author a person id. Same id = same person.
2. Our file data/people.yaml can join two ids ("same"), keep them apart
   ("different") or cut one id in two ("split").
3. Then we look for names that still look alike (same surname, matching
   first letters, shared co-authors) and list them in name-review.md.
"""
import collections
import csv
import json
import math
import random
import re
import sys

from arith_lib import (CONFIDENCE, DATA, ROLE_KINDS, ROOT, TALK_KINDS, display_name, fold, load_raw, load_yaml,
                       name_parts, paper_id, title_key, person_key, raw_files, symposia, write_json)


class Union:
    def __init__(self):
        self.up = {}

    def find(self, x):
        self.up.setdefault(x, x)
        while self.up[x] != x:
            self.up[x] = self.up[self.up[x]]
            x = self.up[x]
        return x

    def join(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.up[rb] = ra


def load_papers(syms):
    """Read all raw files, merge several sources of one symposium, drop duplicates."""
    by_n = {s["n"]: s for s in syms}
    papers, seen, sources = [], {}, collections.defaultdict(list)
    for path in raw_files():
        raw = load_raw(path)
        n = raw["n"]
        if n not in by_n:
            raise SystemExit(f"{path.name}: symposium {n} is not in symposia.yaml")
        sources[n].append({"file": path.name, "source": raw.get("source", ""),
                           "url": raw.get("url", ""), "fetched": raw.get("fetched", ""),
                           "complete": bool(raw.get("complete")), "count": len(raw["papers"])})
        for i, p in enumerate(raw["papers"]):
            if not p.get("authors") or p.get("kind") == "front":
                continue                      # front matter, prefaces, reviewer lists, author index
            dup = [("doi", p["doi"].lower())] if p.get("doi") else []
            dup.append(("title", n, title_key(p["title"])))
            old = next((seen[k] for k in dup if k in seen), None)
            if old is not None:
                old["also"].append(raw.get("source", path.name))
                for k in dup:
                    seen.setdefault(k, old)
                continue
            rec = {"id": paper_id(n, p, i), "n": n, "year": by_n[n]["year"],
                   "title": p["title"].rstrip("."), "doi": p.get("doi", ""),
                   "pages": p.get("pages", ""), "url": p.get("url", ""),
                   "kind": p.get("kind", "paper"), "authors_raw": p["authors"],
                   "source": raw.get("source", path.name), "also": []}
            papers.append(rec)
            for k in dup:
                seen[k] = rec
    return papers, sources


def assign_people(papers, decisions):
    """Give every author of every paper a person id, using dblp ids and our decisions."""
    split_of = {}
    for s in decisions.get("split") or []:
        for pid in s["papers"]:
            split_of[(s["id"], pid)] = s["new_id"]
    uf = Union()
    for s in decisions.get("same") or []:
        for other in s["ids"][1:]:
            uf.join(s["ids"][0], other)
    names = collections.defaultdict(collections.Counter)
    for p in papers:
        ids = []
        for a in p["authors_raw"]:
            key = person_key(a)
            key = split_of.get((key, p["id"]), key)
            pid = uf.find(key)
            ids.append(pid)
            if a.get("role"):                 # "moderator" of a panel, for example
                p.setdefault("roles", {})[pid] = a["role"]
            names[pid][display_name(a["name"])] += 1
            if a.get("pid"):
                names[pid]["\u0000dblp:" + a["pid"]] += 0
        p["authors"] = ids
    return names


def edit_distance(a, b):
    """Number of single-letter changes that turn a into b (Levenshtein)."""
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1]


def given_compatible(g1, g2):
    """'jean michel' vs 'j m' or 'jean' -> True; 'paul' vs 'reto' -> False."""
    if not g1 or not g2:
        return True
    a, b = (g1, g2) if len(g1) <= len(g2) else (g2, g1)
    for x, y in zip(a, b):
        if x == y:
            continue
        if len(x) == 1 and y.startswith(x) or len(y) == 1 and x.startswith(y):
            continue
        return False
    return True


def review(people, coauthors, papers_of, decisions):
    """Find look-alike names. Returns (pairs to check, surname groups, maybe-two-people)."""
    done = set()
    for kind in ("same", "different"):
        for d in decisions.get(kind) or []:
            for a in d["ids"]:
                for b in d["ids"]:
                    done.add((a, b))
    by_surname = collections.defaultdict(list)
    for pid, p in people.items():
        given, sur = name_parts(p["name"])
        p["_given"], p["_sur"] = given, sur
        by_surname[sur].append(pid)
    pairs, groups = [], []
    for sur, ids in sorted(by_surname.items()):
        if len(ids) < 2 or not sur:
            continue
        ids.sort(key=lambda i: people[i]["name"])
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                pa, pb = people[a], people[b]
                if (a, b) in done:
                    continue
                if not given_compatible(pa["_given"], pb["_given"]):
                    continue
                shared = sorted(coauthors[a] & coauthors[b])
                same_full = fold(pa["name"]) == fold(pb["name"])
                score = 2 * len(shared) + (2 if same_full else 0) + (1 if a.startswith("name:") or b.startswith("name:") else 0)
                pairs.append({"a": a, "b": b, "score": score, "shared": shared, "same_full": same_full})
        if len({tuple(people[i]["_given"][:1]) for i in ids}) > 1:
            groups.append((sur, list(ids)))
    # spelling slips: "Matula" / "Matuja", "M. Nagesh Rao" / "M. Negesh Rao"
    surnames = sorted(s for s in by_surname if s)
    for i, s1 in enumerate(surnames):
        for s2 in surnames[i:]:
            if s1 != s2 and (min(len(s1), len(s2)) < 5 or edit_distance(s1, s2) > 1):
                continue
            for a in by_surname[s1]:
                for b in by_surname[s2]:
                    if a >= b and s1 == s2 or a == b or (a, b) in done or (b, a) in done:
                        continue
                    ga, gb = " ".join(people[a]["_given"]), " ".join(people[b]["_given"])
                    if s1 == s2:
                        if given_compatible(people[a]["_given"], people[b]["_given"]):
                            continue          # already handled above
                        if min(len(ga), len(gb)) < 4 or edit_distance(ga, gb) > 1:
                            continue
                    elif not given_compatible(people[a]["_given"], people[b]["_given"]):
                        continue
                    shared = sorted(coauthors[a] & coauthors[b])
                    pairs.append({"a": a, "b": b, "score": 1 + 2 * len(shared), "shared": shared,
                                  "same_full": False, "spelling": True})
    pairs.sort(key=lambda x: (-x["score"], people[x["a"]]["name"]))
    two = []
    for pid, plist in papers_of.items():
        if len(plist) < 3:
            continue
        uf = Union()
        for p in plist:
            others = [a for a in p["authors"] if a != pid]
            uf.find(p["id"])
            for q in plist:
                if q is not p and set(others) & set(q["authors"]) - {pid}:
                    uf.join(p["id"], q["id"])
        clusters = collections.defaultdict(list)
        for p in plist:
            if len(p["authors"]) > 1:
                clusters[uf.find(p["id"])].append(p)
        if len(clusters) < 2:
            continue
        spans = sorted((min(p["year"] for p in c), max(p["year"] for p in c)) for c in clusters.values())
        gap = max(spans[i + 1][0] - spans[i][1] for i in range(len(spans) - 1))
        if gap >= 12:
            two.append({"id": pid, "gap": gap, "clusters": len(clusters)})
    return pairs, groups, two


def layout(people, edges, old, recompute):
    """Positions of the circles. Big groups in the middle, small ones around."""
    pos = {} if recompute else {k: v for k, v in old.items() if k in people}
    missing = [p for p in people if p not in pos]
    if recompute and missing:
        try:
            import networkx as nx
        except ImportError:
            raise SystemExit("--layout needs networkx: pip install networkx")
        g = nx.Graph()
        g.add_nodes_from(people)
        for (a, b), w in edges.items():
            g.add_edge(a, b, weight=w)
        comps = sorted(nx.connected_components(g), key=lambda c: (-len(c), min(c)))
        placed, ring, angle = [], 0.0, 0.0
        for comp in comps:
            sub = g.subgraph(comp)
            k = len(comp)
            if k == 1:
                local = {next(iter(comp)): (0.0, 0.0)}
            else:
                local = nx.spring_layout(sub, seed=7, k=1.0 / math.sqrt(k), iterations=200 if k < 400 else 120)
            r = 40 * math.sqrt(k)
            xs = [p[0] for p in local.values()]
            ys = [p[1] for p in local.values()]
            cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
            span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-9)
            if not placed:
                center = (0.0, 0.0)
                ring = r + 40
            else:
                # walk around a spiral until the group does not touch earlier ones
                while True:
                    center = (ring * math.cos(angle), ring * math.sin(angle))
                    if all(math.hypot(center[0] - x, center[1] - y) > r + rr + 6 for x, y, rr in placed):
                        break
                    angle += max(0.05, (r + 6) / max(ring, 1))
                    if angle > 2 * math.pi:
                        angle -= 2 * math.pi
                        ring += 2 * r + 6
            placed.append((center[0], center[1], r))
            scale = 2 * r / span if k > 1 else 0
            for node, (x, y) in local.items():
                pos[node] = [round(center[0] + (x - cx) * scale, 1), round(center[1] + (y - cy) * scale, 1)]
    rnd = random.Random(1)
    alone = []
    for _ in range(3):                       # new people next to new people: a few rounds
        for p in people:
            if p in pos:
                continue                     # new person, no stored place: put near a co-author
            near = [pos[b if a == p else a] for (a, b) in edges if p in (a, b) and (b if a == p else a) in pos]
            if near:
                base = near[0]
                pos[p] = [round(base[0] + rnd.uniform(-30, 30), 1), round(base[1] + rnd.uniform(-30, 30), 1)]
    alone = sorted(p for p in people if p not in pos)
    if alone:                                # nobody to stand next to: a ring around everything
        r = 60 + max((math.hypot(x, y) for x, y in pos.values()), default=0)
        for k, p in enumerate(alone):
            a = 2 * math.pi * k / len(alone)
            pos[p] = [round(r * math.cos(a), 1), round(r * math.sin(a), 1)]
    return pos


def main():
    recompute = "--layout" in sys.argv
    syms = symposia()
    decisions = load_yaml(DATA / "people.yaml", {})
    papers, sources = load_papers(syms)
    names = assign_people(papers, decisions)

    people = {}
    for pid, counter in names.items():
        dblp_ids = sorted(k[6:] for k in counter if k.startswith("\u0000dblp:"))
        if pid.startswith("dblp:") and pid[5:] in dblp_ids:      # the kept profile goes first
            dblp_ids.remove(pid[5:])
            dblp_ids.insert(0, pid[5:])
        spell = [(c, s) for s, c in counter.items() if not s.startswith("\u0000")]
        spell.sort(key=lambda x: (-x[0], -len(x[1]), x[1]))
        people[pid] = {"id": pid, "name": spell[0][1], "aliases": [s for _, s in spell[1:]],
                       "dblp": dblp_ids, "orcid": "", "affiliations": [], "notes": []}
    for inf in decisions.get("info") or []:
        p = people.get(inf["id"])
        if p:
            p["orcid"] = inf.get("orcid", "") or p["orcid"]
            p["affiliations"] = inf.get("affiliations") or p["affiliations"]
            if inf.get("note"):
                p["notes"].append(inf["note"])

    papers_of = collections.defaultdict(list)    # proceedings papers of a person
    talks_of = collections.defaultdict(list)     # programme talks and chaired sessions of a person
    coauthors = collections.defaultdict(set)
    edges = collections.Counter()                # co-authors of proceedings papers
    talk_edges = collections.Counter()           # co-speakers of a talk (not a panel)
    for p in papers:
        uniq = list(dict.fromkeys(p["authors"]))
        talk = p["kind"] in TALK_KINDS + ROLE_KINDS
        for a in uniq:
            (talks_of if talk else papers_of)[a].append(p)
        if talk:
            if p["kind"] not in ("panel",) + ROLE_KINDS:
                for i, a in enumerate(uniq):
                    for b in uniq[i + 1:]:
                        talk_edges[tuple(sorted((a, b)))] += 1
            continue
        for i, a in enumerate(uniq):
            for b in uniq[i + 1:]:
                coauthors[a].add(b)
                coauthors[b].add(a)
                edges[tuple(sorted((a, b)))] += 1

    pairs, groups, two = review(people, coauthors, papers_of, decisions)

    # confidence: how sure we are that this circle is exactly one real person
    conf = {pid: ("high" if pid.startswith("dblp:") else "medium") for pid in people}
    why = {pid: ("dblp profile" if pid.startswith("dblp:") else
                 "name only, no dblp profile" if papers_of[pid] else
                 "speaker or session chair in an ARITH programme, no paper in the proceedings; known by name only")
           for pid in people}
    for x in pairs:
        for k in ("a", "b"):
            conf[x[k]] = "medium" if conf[x[k]] == "high" else conf[x[k]]
            why[x[k]] = "look-alike name, not checked yet"
    for t in two:
        conf[t["id"]] = "medium" if conf[t["id"]] == "high" else conf[t["id"]]
        why[t["id"]] = "papers fall into unconnected groups years apart, not checked yet"
    for kind in ("same", "different", "split"):
        for d in decisions.get(kind) or []:
            for pid in d.get("ids") or [d.get("id"), d.get("new_id")]:
                if pid in people:
                    conf[pid] = d["confidence"]
                    why[pid] = f"checked ({kind}): {d['evidence']}"
    for pid, p in people.items():
        p["confidence"], p["why"] = conf[pid], why[pid]

    # components = groups of authors linked by co-authorship chains (proceedings papers only;
    # a speaker without a paper is in no group: group -1)
    uf = Union()
    for pid in people:
        if papers_of[pid]:
            uf.find(pid)
    for a, b in edges:
        uf.join(a, b)
    comp = collections.Counter(uf.find(p) for p in people if papers_of[p])
    comp_rank = {root: i for i, (root, _) in enumerate(sorted(comp.items(), key=lambda x: (-x[1], x[0])))}
    group_of = {pid: comp_rank[uf.find(pid)] if papers_of[pid] else -1 for pid in people}

    old = json.loads((DATA / "layout.json").read_text(encoding="utf-8")) if (DATA / "layout.json").exists() else {}
    pos = layout(people, edges + talk_edges, old, recompute)
    write_json(DATA / "layout.json", dict(sorted(pos.items())), compact=False)

    order = sorted(people, key=lambda i: (-len(papers_of[i]), -len(talks_of[i]), people[i]["name"]))
    idx = {pid: i for i, pid in enumerate(order)}
    sym_by_n = {s["n"]: s for s in syms}
    paper_list = sorted(papers, key=lambda p: (p["year"], p["pages"].zfill(9) if p["pages"] else "", p["title"]))
    pidx = {p["id"]: i for i, p in enumerate(paper_list)}

    # The shared page and the shared format know the kinds paper, keynote, invited, talk, panel and
    # session. ARITH also has talks about journal papers and demos: they are shown as "talk", with a note.
    cfg = load_yaml(DATA / "atlas.yaml", {})
    shared_kind = {"journal": "talk", "demo": "talk"}
    note = {"journal": "talk about a journal paper", "demo": "demo"}

    def web(n):   # the page of a symposium: its programme if we read one, otherwise the table of contents
        src = sources.get(n, [])
        prog = [x["url"] for x in src if x.get("source") == "programme" and x.get("url")]
        return (prog or [x["url"] for x in src if x.get("url")] or [""])[-1]

    atlas = {
        "meta": {**{k: cfg[k] for k in ("id", "short", "name", "edition_word", "repo", "site", "intro", "gaps",
                                        "talks_note")},
                 **{k: cfg[k] for k in ("contact_code",) if cfg.get(k)}},   # e-mail for suggestions and corrections
        "workshops": [{"n": s["n"], "year": s["year"], "place": s["place"], "dates": s["dates"], "web": web(s["n"]),
                       "has": bool(sources.get(s["n"])),
                       "papers": sum(1 for p in papers if p["n"] == s["n"] and p["kind"] not in TALK_KINDS + ROLE_KINDS),
                       "talks": sum(1 for p in papers if p["n"] == s["n"] and p["kind"] in TALK_KINDS)} for s in syms],
        "papers": [{"n": p["n"], "y": p["year"], "t": p["title"],
                    "u": f"https://doi.org/{p['doi']}" if p["doi"] else (p["url"] or web(p["n"])),
                    "k": shared_kind.get(p["kind"], p["kind"]), "s": note.get(p["kind"], ""),
                    "a": [idx[a] for a in dict.fromkeys(p["authors"])],
                    **({"r": [[idx[a], r] for a, r in p["roles"].items()]} if p.get("roles") else {})}
                   for p in paper_list],
        "people": [{"id": pid, "name": people[pid]["name"], "al": people[pid]["aliases"],
                    "dblp": people[pid]["dblp"], "orcid": people[pid]["orcid"],
                    "aff": people[pid]["affiliations"], "c": people[pid]["confidence"],
                    "why": people[pid]["why"], "g": group_of[pid],
                    "x": pos[pid][0], "y": pos[pid][1],
                    "p": sorted(pidx[p["id"]] for p in papers_of[pid] + talks_of[pid])} for pid in order],
        "edges": [[idx[a], idx[b], w] for (a, b), w in sorted(edges.items())],
        "groups": [n for _, n in sorted(comp.items(), key=lambda x: (-x[1], x[0]))],
    }
    out = ROOT / "docs" / "atlas.js"
    out.write_text("window.ATLAS = " + json.dumps(atlas, ensure_ascii=False, separators=(",", ":")) + ";\n",
                   encoding="utf-8")
    stamp_page(f"{cfg['short']} Authors Atlas", f"Who wrote with whom at the {cfg['name']} ({cfg['short']}).")

    # The shared format (CONFERENCE-ATLAS.md): what the combined atlas of many conferences reads.
    count = collections.Counter()
    items = []
    for p in paper_list:
        count[p["n"]] += 1
        items.append({"id": f"arith{p['year']}:{count[p['n']] - 1:03d}", "edition": p["n"], "year": p["year"],
                      "kind": shared_kind.get(p["kind"], p["kind"]), "title": p["title"],
                      "session": note.get(p["kind"], ""),
                      "people": [{"id": a, "as_printed": people[a]["name"],
                                  **({"role": p["roles"][a]} if a in p.get("roles", {}) else {})}
                                 for a in dict.fromkeys(p["authors"])]})
    exchange = {
        "format": "conference-atlas-exchange", "version": 1,
        "conference": {k: cfg[k] for k in ("id", "short", "name", "edition_word", "repo", "site")},
        "editions": [{"n": w["n"], "year": w["year"], "dates": w["dates"], "place": w["place"], "web": w["web"],
                      "programme": w["has"]} for w in atlas["workshops"]],
        "people": [{"id": pid, "name": people[pid]["name"], "aliases": people[pid]["aliases"],
                    "dblp": people[pid]["dblp"], "orcid": people[pid]["orcid"],
                    "affiliations": people[pid]["affiliations"], "confidence": people[pid]["confidence"],
                    "why": people[pid]["why"]} for pid in order],
        "items": items,
    }
    write_json(ROOT / "docs" / "exchange.json", exchange)

    with open(DATA / "authors.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "name", "other_spellings", "arith_papers", "arith_talks", "sessions_chaired",
                    "first_year", "last_year",
                    "symposia", "coauthors", "group_rank", "confidence", "why", "dblp", "orcid"])
        for pid in order:
            pl = papers_of[pid] + talks_of[pid]
            w.writerow([pid, people[pid]["name"], "; ".join(people[pid]["aliases"]), len(papers_of[pid]),
                        sum(1 for q in talks_of[pid] if q["kind"] in TALK_KINDS),
                        sum(1 for q in talks_of[pid] if q["kind"] in ROLE_KINDS),
                        min(p["year"] for p in pl), max(p["year"] for p in pl),
                        " ".join(str(n) for n in sorted({p["n"] for p in pl})), len(coauthors[pid]),
                        group_of[pid], people[pid]["confidence"], people[pid]["why"],
                        " ".join(people[pid]["dblp"]), people[pid]["orcid"]])
    with open(DATA / "papers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["arith", "year", "title", "authors", "doi", "pages", "kind", "source", "paper_id"])
        for p in paper_list:
            w.writerow([p["n"], p["year"], p["title"],
                        "; ".join(people[a]["name"] + (f" ({p['roles'][a]})" if a in p.get("roles", {}) else "")
                                  for a in p["authors"]),
                        p["doi"], p["pages"], p["kind"], " + ".join([p["source"]] + p["also"]), p["id"]])

    sizes = atlas["groups"]
    stats = {
        "symposia_total": len(syms),
        "symposia_with_data": len(sources),
        "symposia_complete": sum(1 for n, s in sources.items() if any(x["complete"] for x in s)),
        "papers": sum(1 for p in papers if p["kind"] not in TALK_KINDS + ROLE_KINDS),
        "talks": sum(1 for p in papers if p["kind"] in TALK_KINDS),
        "talks_by_kind": {k: sum(1 for p in papers if p["kind"] == k) for k in TALK_KINDS},
        "sessions_with_chairs": sum(1 for p in papers if p["kind"] in ROLE_KINDS),
        "authors": sum(1 for pid in people if papers_of[pid]),
        "speakers_without_paper": sum(1 for pid in people if not papers_of[pid]),   # or chairs
        "coauthor_links": len(edges),
        "groups": len(sizes),
        "largest_group": sizes[0] if sizes else 0,
        "single_people": sum(1 for s in sizes if s == 1),
        "confidence": {c: sum(1 for p in people.values() if p["confidence"] == c) for c in CONFIDENCE},
        "look_alike_pairs_open": len(pairs),
        "maybe_two_people_open": len(two),
    }
    write_json(DATA / "stats.json", stats)

    def label(pid):
        p = people[pid]
        link = f"[dblp](https://dblp.org/pid/{p['dblp'][0]}.html)" if p["dblp"] else "no dblp profile"
        yrs = sorted({q["year"] for q in papers_of[pid] + talks_of[pid]})
        return f"{p['name']} ({link}; ARITH {', '.join(str(y) for y in yrs)})"

    lines = ["# Names to check", "",
             "Built by `tools/build_arith.py`. Do not edit by hand: write decisions in",
             "`data/people.yaml` (`same`, `different` or `split`) and run the build again.", "",
             "## 1. Look-alike names (maybe one person, maybe two)", "",
             "Same surname and matching first names or initials. Score: 2 points per shared",
             "co-author, 2 if the full names are equal, 1 if one side has no dblp profile.",
             "\"(spelling?)\" marks names that differ by one letter (Matula / Matuja).", ""]
    if not pairs:
        lines.append("None open.")
    for x in pairs[:400]:
        shared = ", ".join(people[s]["name"] for s in x["shared"][:5])
        lines.append(f"- score {x['score']}{' (spelling?)' if x.get('spelling') else ''}: "
                     f"{label(x['a'])} / {label(x['b'])}"
                     + (f"; shared co-authors: {shared}" if shared else ""))
    lines += ["", "## 2. One record, maybe two people", "",
              "A person whose ARITH papers fall into groups with no common co-authors and",
              "at least 12 years apart. Often fine (a long career), sometimes two people.", ""]
    if not two:
        lines.append("None open.")
    for t in sorted(two, key=lambda t: -t["gap"]):
        lines.append(f"- {label(t['id'])}: {t['clusters']} groups, gap {t['gap']} years")
    lines += ["", "## 3. Same surname, different people (for information)", "",
              "Different first names, so most likely different people (like Paul Zimmermann",
              "and Reto Zimmermann).", ""]
    for sur, ids in groups:
        lines.append(f"- **{sur}**: " + "; ".join(label(i) for i in ids))
    (DATA / "name-review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"{stats['papers']} papers + {stats['talks']} talks, {stats['authors']} authors "
          f"+ {stats['speakers_without_paper']} speakers without a paper, {stats['coauthor_links']} co-author links, "
          f"{stats['groups']} groups (largest {stats['largest_group']}), "
          f"{stats['look_alike_pairs_open']} look-alike pairs to check -> docs/atlas.js, docs/exchange.json")


def stamp_page(title, desc):
    """The page docs/index.html is the same in every conference atlas; only its title and description differ."""
    page = ROOT / "docs" / "index.html"
    html = page.read_text(encoding="utf-8")
    t = title.replace("&", "&amp;")
    html = re.sub(r"<title>.*?</title>", f"<title>{t}</title>", html, count=1)
    html = re.sub(r'<meta name="description" content="[^"]*">',
                  '<meta name="description" content="' + desc.replace("&", "&amp;") + '">', html, count=1)
    html = re.sub(r'<h1 id="h1">.*?</h1>', f'<h1 id="h1">{t}</h1>', html, count=1)
    page.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
