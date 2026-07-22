"""Preprocess the ICD-10-CM tabular XML into a compact lookup index.

The raw tabular file (~9 MB) is slow to scan repeatedly. We parse it once and
emit `index/rules.json`, a small map:

    { "<code>": { "excludes1": [<target>, ...],
                  "excludes2": [<target>, ...],
                  "desc": "<description>" } }

Only codes that actually carry an Excludes1/Excludes2 note are stored, so the
index stays tiny and lookups are O(1) per code. Note inheritance (a note on a
parent code applies to its children) is resolved later at validation time by
walking ancestor codes -- we deliberately do NOT flatten it here, to keep the
index minimal.

A `<target>` is one of:
    {"type": "exact",  "code": "R00.0",  "raw": "R00.0"}
    {"type": "family", "code": "T80.211","raw": "T80.211-"}   # includes children
    {"type": "range",  "lo": "P35", "hi": "P39", "raw": "P35-P39"}
"""
from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET

# Notes we care about for this validator.
NOTE_TAGS = ("excludes1", "excludes2")

# A range: two codes joined by a hyphen, e.g. "P35-P39", "T36-T50", "O00-O9A".
_RANGE_RE = re.compile(
    r"[A-Z][0-9][0-9A-Z]?(?:\.[0-9A-Z]+)?\s*[-–]\s*[A-Z][0-9][0-9A-Z]?(?:\.[0-9A-Z]+)?"
)
# A single code, optionally trailing "-" (family) or ".-" (category family),
# e.g. "R00.0", "Z16.-", "T80.211-". Must start with a letter followed by a digit
# so it won't match ordinary words inside the note text.
_CODE_RE = re.compile(r"[A-Z][0-9][0-9A-Z]?(?:\.[0-9A-Z]*)?-?")


def extract_targets(text: str) -> list[dict]:
    """Pull the ICD code references out of a note's parenthetical clauses."""
    targets: list[dict] = []
    for group in re.findall(r"\(([^)]*)\)", text):
        # Ranges first, then remove them so the single-code pass can't re-match.
        for rng in _RANGE_RE.findall(group):
            lo, hi = re.split(r"\s*[-–]\s*", rng, maxsplit=1)
            targets.append(
                {"type": "range", "lo": lo.strip()[:3], "hi": hi.strip()[:3], "raw": rng.strip()}
            )
        remainder = _RANGE_RE.sub(" ", group)
        for tok in _CODE_RE.findall(remainder):
            family = tok.endswith("-")
            base = tok.rstrip("-").rstrip(".")
            if not base:
                continue
            targets.append(
                {"type": "family" if family else "exact", "code": base, "raw": tok}
            )
    return targets


def build(xml_path: str) -> dict:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    rules: dict[str, dict] = {}

    for diag in root.iter("diag"):
        name_el = diag.find("name")
        if name_el is None or not name_el.text:
            continue
        code = name_el.text.strip()

        entry: dict = {}
        for tag in NOTE_TAGS:
            # Direct children only -- a nested child <diag> owns its own notes.
            for block in diag.findall(tag):
                for note in block.findall("note"):
                    txt = "".join(note.itertext())
                    tgts = extract_targets(txt)
                    if tgts:
                        entry.setdefault(tag, []).extend(tgts)
        if entry:
            desc_el = diag.find("desc")
            if desc_el is not None and desc_el.text:
                entry["desc"] = desc_el.text.strip()
            rules[code] = entry

    return rules


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.abspath(os.path.join(here, "..", ".."))
    default_xml = os.path.join(root_dir, "icd10_data", "icd10cm-tabular-2026.xml")
    xml_path = sys.argv[1] if len(sys.argv) > 1 else default_xml
    out_path = os.path.join(root_dir, "index", "rules.json")

    if not os.path.exists(xml_path):
        sys.exit(f"XML not found: {xml_path}")

    rules = build(xml_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(rules, fh, separators=(",", ":"), sort_keys=True)

    n_ex1 = sum(1 for r in rules.values() if "excludes1" in r)
    n_ex2 = sum(1 for r in rules.values() if "excludes2" in r)
    size_kb = os.path.getsize(out_path) / 1024
    print(f"Wrote {out_path}")
    print(f"  codes with notes : {len(rules)}")
    print(f"  with Excludes1   : {n_ex1}")
    print(f"  with Excludes2   : {n_ex2}")
    print(f"  index size       : {size_kb:.1f} KB")


if __name__ == "__main__":
    main()
