# charta — ICD-10 Excludes1/Excludes2 Validator

A deterministic engine that validates a set of ICD-10-CM codes against the
`Excludes1` and `Excludes2` notes defined in the official CDC tabular XML, and
returns a **structured list of errors and warnings**.

- **Excludes1** → hard **ERROR** ("NOT CODED HERE" — the two codes must never appear together)
- **Excludes2** → **WARNING** ("Not included here" — both may be valid; flagged for review)

## Design: optimize the XML into a fast lookup index

The raw tabular file `icd10cm-tabular-2026.xml` is ~9 MB. Scanning it per query
is wasteful, so we preprocess it **once** into a compact index (`index/rules.json`,
~600 KB) keyed by code:

```json
{ "A04": { "excludes1": [ {"type":"family","code":"A05","raw":"A05.-"}, ... ],
           "desc": "Other bacterial intestinal infections" } }
```

Only codes that actually carry a note are stored, so lookups are O(1) per code.

**Note inheritance is not flattened into the index** (that would bloat it).
Instead it is resolved at query time: a note on a parent code (e.g. `I47`) applies
to its children (`I47.1`, `I47.2`), so for each input code we union the rules of
the code and all of its ancestor prefixes (see `matcher.ancestor_codes`).

**Target references** in a note come in three shapes, all handled by
`matcher.code_matches`:
| shape  | example    | meaning                                  |
|--------|------------|------------------------------------------|
| exact  | `R00.0`    | that code (or a deeper child)            |
| family | `A05.-`    | that category and all its children       |
| range  | `P35-P39`  | any code whose category is in [lo, hi]   |

## Layout

```
src/charta/build_index.py   # XML -> index/rules.json (run once)
src/charta/matcher.py       # normalize / ancestry / target matching
src/charta/validator.py     # engine -> list[Finding]
src/charta/cli.py           # terminal interface
index/rules.json            # generated, committed compact index
tests/test_validator.py
```

## Usage

```bash
export PYTHONPATH=src

# validate a set of codes (spec example)
python3 -m charta.cli I47.2 I47.1 J10.1 B01.1 A01.0

# a real Excludes1 conflict
python3 -m charta.cli A04.0 A18.32

# structured JSON output
python3 -m charta.cli --json A04.0 A18.32

# pipe / interactive REPL
echo "A06.0, B60.2" | python3 -m charta.cli
python3 -m charta.cli            # prompts for codes

# rebuild the index from the raw XML
python3 src/charta/build_index.py [path/to/icd10cm-tabular-2026.xml]
```

`Validator.validate(codes)` returns `list[Finding]`, each with
`severity`, `rule`, `code`, `conflicting`, `target_raw`, `message`.

## Tests

```bash
python3 -m pytest tests/ -q
```

## Scope / assumptions

- Only `Excludes1` and `Excludes2` are checked (per requirements).
- Notes at chapter/section level (which apply to broad ranges) are not indexed;
  only diagnosis-level (`<diag>`) notes are. This covers specific-code checks.
- Range comparison is lexicographic on the 3-char category, which is correct for
  the fixed `Letter+2` ICD-10 category format.
