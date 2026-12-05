"""Reading and writing regression results in econparity's common CSV format.

Each file holds one estimation result, one row per coefficient:

    term,estimate,std_error,nobs,n_clusters,n_params

Only ``term``, ``estimate`` and ``std_error`` are required. The optional
columns hold the same value on every row and help explain differences.
Column names from common tools are accepted too, so the output of R's
``broom::tidy()`` (term, estimate, std.error) can be read directly.
"""

from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

_COLUMN_ALIASES = {
    "term": "term",
    "variable": "term",
    "name": "term",
    "estimate": "estimate",
    "coef": "estimate",
    "coefficient": "estimate",
    "std_error": "std_error",
    "std.error": "std_error",
    "std. error": "std_error",
    "std_err": "std_error",
    "se": "std_error",
    "nobs": "nobs",
    "n": "nobs",
    "n_clusters": "n_clusters",
    "g": "n_clusters",
    "n_params": "n_params",
    "k": "n_params",
}

_MISSING = {"", ".", "na", "nan", "none", "null"}

_INTERCEPT_ALIASES = {"(intercept)", "intercept", "_cons", "cons", "const"}


def normalize_term(name: str) -> str:
    """Map the intercept's spelling in Stata, R and Python to one name."""
    stripped = name.strip()
    if stripped.lower() in _INTERCEPT_ALIASES:
        return "(Intercept)"
    return stripped


@dataclass
class Result:
    """One estimation result from one source (a language or package)."""

    label: str
    estimates: Dict[str, float]
    std_errors: Dict[str, float]
    nobs: Optional[int] = None
    n_clusters: Optional[int] = None
    n_params: Optional[int] = None
    terms: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.terms:
            self.terms = list(self.estimates)


def _to_float(value: Optional[str]) -> Optional[float]:
    if value is None or value.strip().lower() in _MISSING:
        return None
    return float(value)


def _to_int(value: Optional[str]) -> Optional[int]:
    number = _to_float(value)
    if number is None or math.isnan(number):
        return None
    return int(round(number))


def read_csv(path: str, label: Optional[str] = None) -> Result:
    """Read one result file. The label defaults to the file name."""
    if label is None:
        label = os.path.splitext(os.path.basename(path))[0]

    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{path}: file is empty")
        columns = {}
        for raw in reader.fieldnames:
            key = _COLUMN_ALIASES.get(raw.strip().lower())
            if key and key not in columns:
                columns[key] = raw
        missing = [c for c in ("term", "estimate", "std_error") if c not in columns]
        if missing:
            raise ValueError(
                f"{path}: missing required column(s): {', '.join(missing)}. "
                f"Found: {', '.join(reader.fieldnames)}"
            )

        estimates: Dict[str, float] = {}
        std_errors: Dict[str, float] = {}
        terms: List[str] = []
        extras: Dict[str, Optional[int]] = {"nobs": None, "n_clusters": None, "n_params": None}

        for line_no, row in enumerate(reader, start=2):
            term = normalize_term(row[columns["term"]])
            if term in estimates:
                raise ValueError(f"{path}:{line_no}: duplicate term {term!r}")
            estimate = _to_float(row[columns["estimate"]])
            std_error = _to_float(row[columns["std_error"]])
            if estimate is None or std_error is None:
                raise ValueError(f"{path}:{line_no}: missing estimate or std_error for {term!r}")
            estimates[term] = estimate
            std_errors[term] = std_error
            terms.append(term)
            for key in extras:
                if extras[key] is None and key in columns:
                    extras[key] = _to_int(row[columns[key]])

    if not terms:
        raise ValueError(f"{path}: no coefficient rows")
    return Result(label, estimates, std_errors, terms=terms, **extras)


def write_csv(
    path: str,
    terms: Iterable[str],
    estimates: Iterable[float],
    std_errors: Iterable[float],
    nobs: Optional[int] = None,
    n_clusters: Optional[int] = None,
    n_params: Optional[int] = None,
) -> None:
    """Write one result in econparity's CSV format."""
    rows = list(zip(terms, estimates, std_errors))
    if not rows:
        raise ValueError("no coefficients to write")

    def fmt(value: Optional[int]) -> str:
        return "" if value is None else str(int(value))

    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["term", "estimate", "std_error", "nobs", "n_clusters", "n_params"])
        for term, estimate, std_error in rows:
            writer.writerow(
                [term, repr(float(estimate)), repr(float(std_error)),
                 fmt(nobs), fmt(n_clusters), fmt(n_params)]
            )
