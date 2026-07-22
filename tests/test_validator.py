"""Tests for the ICD-10 Excludes1/Excludes2 engine, using a small hand-built index
plus a couple of checks against the real generated index when present."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from charta.matcher import ancestor_codes, code_matches
from charta.validator import Validator

FIXTURE = {
    "A04": {"excludes1": [{"type": "exact", "code": "A18.32", "raw": "A18.32"},
                          {"type": "family", "code": "A05", "raw": "A05.-"}],
            "desc": "Other bacterial intestinal infections"},
    "A06": {"excludes2": [{"type": "exact", "code": "B60.2", "raw": "B60.2"}],
            "desc": "Amebiasis"},
    "C00": {"excludes1": [{"type": "range", "lo": "D10", "hi": "D36", "raw": "D10-D36"}],
            "desc": "Malignant neoplasm of lip"},
}


def V():
    return Validator(FIXTURE)


def test_ancestors_inheritance():
    assert ancestor_codes("I47.2") == ["I47", "I47.2"]
    assert ancestor_codes("T80.211") == ["T80", "T80.2", "T80.21", "T80.211"]


def test_matching():
    assert code_matches("A05.9", {"type": "family", "code": "A05"})
    assert not code_matches("A06.0", {"type": "family", "code": "A05"})
    assert code_matches("D25.1", {"type": "range", "lo": "D10", "hi": "D36"})
    assert not code_matches("D40.0", {"type": "range", "lo": "D10", "hi": "D36"})
    assert code_matches("A18.32", {"type": "exact", "code": "A18.32"})


def test_excludes1_is_error_via_inheritance():
    # A04.0 inherits A04's Excludes1 note.
    findings = V().validate(["A04.0", "A18.32"])
    assert len(findings) == 1
    assert findings[0].severity == "ERROR"
    assert findings[0].rule == "Excludes1"


def test_excludes2_is_warning():
    findings = V().validate(["A06.0", "B60.2"])
    assert len(findings) == 1
    assert findings[0].severity == "WARNING"


def test_family_and_range_targets():
    assert V().validate(["A04.0", "A05.9"])[0].severity == "ERROR"
    assert V().validate(["C00.1", "D25.0"])[0].severity == "ERROR"


def test_no_false_positive():
    assert V().validate(["A04.0", "A06.0"]) == []


def test_dedupe_symmetric():
    # duplicate/symmetric declarations collapse to one finding
    findings = V().validate(["A18.32", "A04.0", "A05.1"])
    ex1 = [f for f in findings if f.rule == "Excludes1"]
    keys = {(f.rule, frozenset((f.code, f.conflicting))) for f in ex1}
    assert len(keys) == len(ex1)


def test_real_index_smoke():
    path = os.path.join(os.path.dirname(__file__), "..", "index", "rules.json")
    if not os.path.exists(path):
        return
    v = Validator.from_index(path)
    # example set from the spec: no Excludes1/2 issues
    assert v.validate(["I47.2", "I47.1", "J10.1", "B01.1", "A01.0"]) == []


if __name__ == "__main__":
    import subprocess
    raise SystemExit(subprocess.call(["python3", "-m", "pytest", __file__, "-q"]))
