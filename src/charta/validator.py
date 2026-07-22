"""Deterministic ICD-10 Excludes1 / Excludes2 validation engine.

Given an ordered list of ICD-10 codes, report:
  - Excludes1 violations as ERRORs   (the two codes must never appear together)
  - Excludes2 violations as WARNINGs (both may appear, flagged for awareness)

Note inheritance is resolved per-code by unioning the rules of the code and all
of its ancestor codes (see matcher.ancestor_codes).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict

from .matcher import ancestor_codes, code_matches, normalize

_DEFAULT_INDEX = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "index", "rules.json"
)


@dataclass(frozen=True)
class Finding:
    severity: str          # "ERROR" | "WARNING"
    rule: str              # "Excludes1" | "Excludes2"
    code: str              # the code carrying the note
    conflicting: str       # the other present code that matched the target
    target_raw: str        # the raw target reference from the note
    message: str

    def as_dict(self) -> dict:
        return asdict(self)


class Validator:
    def __init__(self, rules: dict):
        self._rules = rules

    @classmethod
    def from_index(cls, path: str = _DEFAULT_INDEX) -> "Validator":
        with open(path, encoding="utf-8") as fh:
            return cls(json.load(fh))

    def describe(self, code: str) -> str:
        """Best-effort human description for a code (walks up to a known parent)."""
        for anc in reversed(ancestor_codes(code)):
            entry = self._rules.get(anc)
            if entry and "desc" in entry:
                return entry["desc"]
        return ""

    def _effective_targets(self, code: str, tag: str) -> list[dict]:
        """Union of a tag's targets across the code and its ancestors."""
        targets: list[dict] = []
        for anc in ancestor_codes(code):
            entry = self._rules.get(anc)
            if entry and tag in entry:
                targets.extend(entry[tag])
        return targets

    def validate(self, codes: list[str]) -> list[Finding]:
        clean = [normalize(c) for c in codes if c and c.strip()]
        findings: list[Finding] = []

        checks = (
            ("excludes1", "ERROR", "Excludes1"),
            ("excludes2", "WARNING", "Excludes2"),
        )

        for i, code in enumerate(clean):
            for tag, severity, label in checks:
                for tgt in self._effective_targets(code, tag):
                    for j, other in enumerate(clean):
                        if j == i:
                            continue
                        if code_matches(other, tgt):
                            findings.append(
                                self._make(severity, label, code, other, tgt)
                            )

        return self._dedupe(findings)

    def _make(self, severity, label, code, other, tgt) -> Finding:
        cdesc = self.describe(code)
        odesc = self.describe(other)
        c = f"{code} ({cdesc})" if cdesc else code
        o = f"{other} ({odesc})" if odesc else other
        if label == "Excludes1":
            msg = f"Excludes1 conflict: {c} must never be coded together with {o}."
        else:
            msg = f"Excludes2 note: {c} and {o} are distinct; verify both are intended."
        return Finding(severity, label, code, other, tgt.get("raw", ""), msg)

    @staticmethod
    def _dedupe(findings: list[Finding]) -> list[Finding]:
        """Collapse symmetric / inherited duplicates.

        An Excludes1 between A and B is often declared on both sides and inherited
        from parents; treat (rule, {A,B}) as one finding.
        """
        seen: set = set()
        out: list[Finding] = []
        for f in findings:
            key = (f.rule, frozenset((f.code, f.conflicting)))
            if key in seen:
                continue
            seen.add(key)
            out.append(f)
        # errors first, then warnings, stable within
        out.sort(key=lambda f: 0 if f.severity == "ERROR" else 1)
        return out
