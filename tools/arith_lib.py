"""Shared helpers for the ARITH authors atlas.

Words used here:
- *raw file*: one JSON file per symposium in data/raw/, a copy of the
  table of contents as a source (dblp, IEEE Xplore, the ARITH site) gave it.
- *person*: one real human. Most persons come from dblp, which gives every
  author a "pid" (person id). dblp already separates many people with the
  same name: it adds a number, e.g. "Wei Wang 0001" and "Wei Wang 0002".
- *override file* data/people.yaml: our own decisions on top of dblp
  (two records are one person, one record is two people, ORCID,
  affiliations), each with a confidence and the evidence.
"""
import json
import pathlib
import re
import unicodedata

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
SUFFIX = re.compile(r"\s+\d{4}$")          # dblp homonym number, "Wei Wang 0001"
CONFIDENCE = ("high", "medium", "low")
# Kinds of items in a raw file. "paper" (the default) is a paper of the
# proceedings; "front" is front matter (preface, committees), skipped.
# The others are talks of the printed programme that are NOT in the
# proceedings: they count separately and never change the paper numbers.
TALK_KINDS = ("keynote", "invited", "journal", "panel", "demo")
# "session": a session of the programme with its chair(s). Not a talk: it only
# records who chaired it. Counted apart from papers and talks, never a link.
ROLE_KINDS = ("session",)
KINDS = ("paper", "front") + TALK_KINDS + ROLE_KINDS


def load_yaml(path, default):
    if not path.exists():
        return default
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return default if data is None else data


def symposia():
    return load_yaml(DATA / "symposia.yaml", [])


def raw_files():
    return sorted(RAW.glob("*.json"))


def load_raw(path):
    return json.loads(path.read_text(encoding="utf-8"))


def display_name(name):
    """'Wei Wang 0001' -> 'Wei Wang'."""
    return SUFFIX.sub("", name.strip())


def fold(text):
    """Lower case, no accents, only letters and spaces: 'Lefèvre' -> 'lefevre'."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.replace("ß", "ss").replace("ø", "o").replace("ł", "l").replace("æ", "ae")
    text = re.sub(r"[^a-zA-Z ]+", " ", text).lower()
    return re.sub(r"\s+", " ", text).strip()


def title_key(title):
    """Title for finding duplicates: no accents, no punctuation, digits kept."""
    t = unicodedata.normalize("NFKD", title)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def name_parts(name):
    """Split a name into (given names, surname), folded.

    'Jean-Michel Muller' -> (['jean', 'michel'], 'muller').
    Particles stay with the surname: 'Florent de Dinechin' -> (['florent'], 'de dinechin').
    """
    words = fold(display_name(name)).split()
    if not words:
        return [], ""
    particles = {"de", "da", "di", "van", "von", "der", "den", "del", "la", "le", "du", "dos"}
    i = len(words) - 1
    while i > 0 and words[i - 1] in particles:
        i -= 1
    return words[:i], " ".join(words[i:])


def person_key(author):
    """Default person id: the dblp pid if known, else the folded name."""
    if author.get("pid"):
        return "dblp:" + author["pid"]
    return "name:" + fold(display_name(author["name"])).replace(" ", "-")


def paper_id(sym_n, paper, index):
    if paper.get("key"):
        return paper["key"]
    if paper.get("doi"):
        return "doi:" + paper["doi"].lower()
    return f"arith{sym_n}:{index:03d}"


def slug(text, n=40):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", fold(text)))[:n].strip("-")


def write_json(path, obj, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        text = json.dumps(obj, ensure_ascii=False, indent=1)
    path.write_text(text + "\n", encoding="utf-8")
