"""charta — ICD-10 Excludes1/Excludes2 validator.

Simple function API:

    >>> from charta import validate
    >>> for f in validate(["A04.0", "A18.32"]):
    ...     print(f.severity, f.rule, f.message)
    ERROR Excludes1 ...

`validate(codes)` returns a structured `list[Finding]`; `validate(codes, as_dict=True)`
returns a `list[dict]`. The rules index is loaded once and cached.
"""
from __future__ import annotations

from .validator import Finding, Validator

_VALIDATOR = None


def get_validator() -> Validator:
    global _VALIDATOR
    if _VALIDATOR is None:
        _VALIDATOR = Validator.from_index()
    return _VALIDATOR


def validate(codes, as_dict: bool = False):
    """Validate a list of ICD-10 codes -> structured list of findings."""
    findings = get_validator().validate(list(codes))
    return [f.as_dict() for f in findings] if as_dict else findings


__all__ = ["validate", "get_validator", "Validator", "Finding"]
