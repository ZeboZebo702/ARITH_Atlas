# ARITH authors atlas

**Open the atlas: https://zebozebo702.github.io/ARITH_Atlas/**

A map of the people of the IEEE Symposium on Computer Arithmetic (ARITH),
from the first symposium in 1969 to today.

- **A circle** is one person who published at least one paper at ARITH.
  Click it to see the person's ARITH papers, years and co-authors.
- **A line** joins two people who wrote a paper together. A thicker line
  means more joint papers.
- **A group** is a set of people linked by chains of co-authors. Example:
  if A wrote with B, and B wrote with C, then A, B and C are in one group,
  even if A and C never met. People who always wrote alone stay single.

This atlas is one of several conference atlases. The combined
[Atlas of Science Conferences](https://zebozebo702.github.io/Atlas_Science/)
([repository](https://github.com/ZeboZebo702/Atlas_Science)) joins it with the atlases of IWLS and IWSBP,
so one person can be followed across conferences.

## Why it is useful

- For the ARITH organisers: who the community is, how it grew, which
  groups and schools exist, who connects them, who has not come back for
  a long time (people to invite).
- For a funding request: one picture shows 50+ years of a field and
  more than a thousand authors, with numbers that can be checked.

## Where the data comes from

1. **dblp** (https://dblp.org), the open computer science bibliography.
   It has the tables of contents of ARITH and gives every author a
   person id, so it already separates many people with the same name.
2. **The ARITH archives**: https://www.arithsymposium.org/index.php/test-2/,
   https://www.arith2026.org/archive.html and the proceedings archive
   https://www.acsel-lab.com/arithmetic/ (papers of ARITH 1-27).
3. **IEEE Xplore** tables of contents, to fill gaps and to read
   affiliations (where a person worked) and ORCID numbers.

Every list keeps its source, link and date (`data/raw/*.json`).

## Same name, different people

Names can be misleading:

- Different people, same surname: Paul Zimmermann (INRIA, France) and
  Reto Zimmermann (ETH Zurich, then industry) are not relatives.
- Same full name, different people: common Chinese, Korean and other
  names can belong to several researchers ("Wei Wang").
- One person, several spellings: "J.-M. Muller" and "Jean-Michel Muller",
  "Lefèvre" and "Lefevre".

How we decide:

1. We start from the dblp person id. dblp already splits many namesakes
   (it writes "Wei Wang 0001", "Wei Wang 0002").
2. The build looks for names that still look alike and lists them in
   `data/name-review.md` (same surname, matching first names or initials,
   shared co-authors).
3. A person checks each case with the affiliation in the papers, ORCID,
   home pages and co-authors, and writes the decision in
   `data/people.yaml` with the evidence and a **confidence**:
   - **high** (sure): a dblp profile and nothing suspicious, or checked by
     ORCID / affiliation;
   - **medium** (check): a look-alike name or a name without a dblp
     profile that nobody has checked yet;
   - **low** (unsure): checked, but the evidence is weak.

The viewer can colour every circle by this confidence.

## Status (26 November 2026)

- All 33 symposia, ARITH 1 (1969) to ARITH 33 (2026): 970 papers,
  1270 people, 2250 co-author links, 265 separate groups. The largest
  group holds 557 people.
- ARITH 2-33 come from the dblp tables of contents. ARITH 1 (Minneapolis,
  1969) has no proceedings of its own: its 11 papers were printed in IEEE
  Transactions on Computers, August 1970; the list comes from acsel-lab,
  the records from dblp.
- A check against Crossref (the DOI registry) found no missing papers with
  authors, only front matter (covers, committees, author index). One 1985
  paper without authors in Crossref ("A fast algorithm for the symmetric
  eigenvalue problem") is not in dblp and not in the atlas yet.
- Names: 18 look-alike cases were checked and written to
  `data/people.yaml` (for example "Matuja" is a misprint of Matula,
  "Ping Tak" + "Peter Tang" is one person). 18 people whose papers fall
  into far-apart groups are still marked "check" (most look like long
  careers).
- Talks outside the proceedings (added 26 November 2026). Since 2017 the
  programme of ARITH has more than the papers of the proceedings: keynotes,
  invited talks, talks about journal papers, panels and demos. Example:
  at ARITH 33 in Fulda the programme has 25 talks of papers (23 papers of
  the proceedings + 2 talks of journal papers), plus 2 keynotes and 9
  demos. The atlas now keeps 36 such talks from the programmes of
  2017-2026 (14 keynotes, 7 invited talks, 2 journal talks, 4 panels,
  9 demos) in `data/raw/program-*.json`. They are counted apart: the
  numbers above (970 papers, 2250 links, 265 groups) are proceedings
  only. 29 speakers have no paper in the proceedings (for example Bill
  Dally, Norman Jouppi). In the viewer a talk has a label (keynote,
  panel...), a joint talk is a dashed line, a panel gives no line, and the
  box "talks outside the proceedings" turns them all off. Not done yet:
  the programme of 2019 was not found; programmes before 2017 are not
  read; ARITH 2020 had no extra talks.
- Roles (added 26 November 2026). The programmes also name who led what:
  the chair of each session (77 sessions of 2017, 2018, 2021-2026, list
  in `data/session-chairs.txt`) and the moderator or organizer of a panel
  (written as "Name [moderator]" in `data/program-talks.txt`). A role is
  shown in the person's card ("Chaired sessions", "panel moderator") and
  never makes a line. Committee members are not included: not all of them
  come to the symposium. Two people appear only as chairs (no paper in
  the proceedings): Nathalie Revol and Jiafeng Xie.
- Viewer (26 November 2026). The viewer is in English only (the owner's
  decision: the atlas is meant for the international ARITH organizers).
  The menu "Bright" lights up one kind of people and fades the rest:
  paper authors, speakers of talks, session chairs or panel members; the
  side card then lists them, most active first.
- Own repository (2 December 2026). The atlas moved to this public
  repository and now uses the page of all conference atlases
  (`docs/index.html`, the same file as in IWSBP, IWLS and the combined
  atlas). Talks about journal papers and demos are shown there as "talk",
  with a note. Every build also writes `docs/exchange.json`, the shared
  format described in [`CONFERENCE-ATLAS.md`](CONFERENCE-ATLAS.md). The
  data and the way people are told apart (dblp person ids) did not change,
  so this atlas keeps its own build scripts (`tools/build_arith.py`).

## Files

| File | What it is |
|------|-----------|
| `data/atlas.yaml` | Settings of this atlas: name, links, texts of the page |
| `data/symposia.yaml` | All symposia: number, year, dates, place, dblp key |
| `data/raw/*.json` | Tables of contents as read from the sources |
| `data/program-talks.txt`, `data/session-chairs.txt`, `data/raw/program-*.json` | Talks of the programmes that are not in the proceedings: the list typed from the programme pages, and the files built from it |
| `data/people.yaml` | Our decisions: same person, different people, split, ORCID |
| `data/name-review.md` | Built list of names a human should check |
| `data/authors.csv` | Built table: one line per person (papers, years, co-authors) |
| `data/papers.csv` | Built table: one line per paper |
| `data/stats.json` | Built totals |
| `data/layout.json` | Positions of the circles in the picture |
| `docs/index.html`, `docs/atlas.js` | The web page (the same page as in every conference atlas) and its data |
| `docs/exchange.json` | The same data in the shared format, read by the combined atlas |
| `tools/` | Scripts: build, check, import from dblp, import of programme talks (`import_program.py`) |

## How to rebuild

```
pip install -r requirements.txt
python3 tools/check_arith.py          # check the data
python3 tools/build_arith.py          # build tables, docs/atlas.js and docs/exchange.json
python3 tools/build_arith.py --layout # also new positions (needs networkx, scipy)
```

Open `docs/index.html` in a browser to see the picture.

## Visit counter

The page counts visits with [GoatCounter](https://www.goatcounter.com/). It sets no cookies and
stores no personal data: only the page, the site a visitor came from, the country, the browser
and the screen size.
