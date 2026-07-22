"""Code normalization, ancestry, and target matching.

These helpers are what make the lookup fast and inheritance-aware without
storing a flattened (and much larger) index.
"""
from __future__ import annotations


def normalize(code: str) -> str:
    return code.strip().upper()


def ancestor_codes(code: str) -> list[str]:
    """All prefix codes that could carry an inherited note, broad -> specific.

    e.g. "I47.2" -> ["I47", "I47.2"];  "T80.211" -> ["T80","T80.2","T80.21","T80.211"]
    A note on any of these applies to `code`.
    """
    code = normalize(code)
    out: list[str] = []
    if len(code) >= 3:
        out.append(code[:3])
    if "." in code:
        head, tail = code.split(".", 1)
        for i in range(1, len(tail) + 1):
            out.append(f"{head}.{tail[:i]}")
    else:
        for i in range(4, len(code) + 1):
            out.append(code[:i])
    if code not in out:
        out.append(code)
    # de-dup, preserve order
    seen: list[str] = []
    for c in out:
        if c not in seen:
            seen.append(c)
    return seen


def code_matches(code: str, target: dict) -> bool:
    """Does an actual `code` satisfy a target reference from a note?

    - range : code's 3-char category falls within [lo, hi] (lexicographic, which
              is correct for the fixed Letter+2 category format, incl. codes like O9A).
    - family: code equals the base or is a more specific child of it.
    - exact : code equals the base (or a deeper child of it).
    """
    code = normalize(code)
    t = target["type"]
    if t == "range":
        return target["lo"] <= code[:3] <= target["hi"]
    base = target["code"].upper()
    if code == base or code.startswith(base + "."):
        return True
    if t == "family":
        return code.startswith(base)
    return False
