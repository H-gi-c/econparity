"""Compare estimation results across sources and explain the differences."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .results import Result

# Standard-error ratios that agree to this relative spread count as one
# constant factor (i.e. the same estimator, scaled differently).
CONSTANT_RATIO_TOL = 1e-4
# How closely a constant factor must match a known correction to name it.
CORRECTION_MATCH_TOL = 1e-6


@dataclass
class Comparison:
    """How one source compares with the reference source."""

    reference: Result
    other: Result
    common_terms: List[str]
    only_reference: List[str]
    only_other: List[str]
    estimate_diffs: Dict[str, float]
    se_ratios: Dict[str, float]
    estimates_match: bool
    std_errors_match: bool
    notes: List[str] = field(default_factory=list)

    @property
    def all_match(self) -> bool:
        return (
            self.estimates_match
            and self.std_errors_match
            and not self.only_reference
            and not self.only_other
            and _same_or_unknown(self.reference.nobs, self.other.nobs)
        )


def _same_or_unknown(a: Optional[int], b: Optional[int]) -> bool:
    return a is None or b is None or a == b


def _close(a: float, b: float, rtol: float, atol: float) -> bool:
    return math.isclose(a, b, rel_tol=rtol, abs_tol=atol)


def _relative_diff(a: float, b: float) -> float:
    scale = max(abs(a), abs(b))
    return 0.0 if scale == 0 else abs(a - b) / scale


def known_corrections(
    nobs: Optional[int], n_params: Optional[int], n_clusters: Optional[int]
) -> Dict[str, float]:
    """Scale factors on standard errors that common software applies."""
    found: Dict[str, float] = {}
    n, k, g = nobs, n_params, n_clusters
    if n is not None and k is not None and n > k:
        found[f"sqrt(n/(n-k)) with n={n}, k={k} (e.g. HC1 vs HC0 robust SEs)"] = math.sqrt(n / (n - k))
        found[f"sqrt((n-1)/(n-k)) with n={n}, k={k}"] = math.sqrt((n - 1) / (n - k))
    if g is not None and g > 1:
        found[f"sqrt(G/(G-1)) with G={g} clusters"] = math.sqrt(g / (g - 1))
        if n is not None and k is not None and n > k:
            found[
                f"sqrt(G/(G-1) * (n-1)/(n-k)) with G={g}, n={n}, k={k} "
                "(Stata's cluster correction for regress)"
            ] = math.sqrt(g / (g - 1) * (n - 1) / (n - k))
    return found


def _first_known(*values: Optional[int]) -> Optional[int]:
    for value in values:
        if value is not None:
            return value
    return None


def _explain(cmp: Comparison) -> List[str]:
    ref, other = cmp.reference, cmp.other
    notes: List[str] = []

    if not _same_or_unknown(ref.nobs, other.nobs):
        notes.append(
            f"Sample sizes differ (N={ref.nobs} in {ref.label}, N={other.nobs} in {other.label}). "
            "Check how each source handles missing values and singleton groups: "
            "Stata's reghdfe drops singleton groups by default, so compare that with "
            "the singleton setting of the R or Python estimator."
        )

    if cmp.only_reference or cmp.only_other:
        notes.append(
            "Some terms appear in only one source. Common causes are different names for "
            "factor levels or interactions, a different base level, or terms that one "
            "estimator absorbs or drops as collinear."
        )

    if not cmp.common_terms:
        notes.append("No terms in common, so nothing could be compared.")
        return notes

    if not cmp.estimates_match:
        notes.append(
            "Point estimates differ, so the two models are not the same (sample, "
            "specification, weights or fixed effects). Resolve this before comparing "
            "standard errors."
        )
        return notes

    if cmp.std_errors_match:
        notes.append("Point estimates and standard errors match.")
        return notes

    ratios = [r for r in cmp.se_ratios.values() if math.isfinite(r) and r > 0]
    if len(ratios) < 2:
        notes.append(
            "Standard errors differ. With only one comparable term, a constant scaling "
            "cannot be told apart from a different variance estimator."
        )
        return notes

    low, high = min(ratios), max(ratios)
    mean = sum(ratios) / len(ratios)
    if (high - low) / mean <= CONSTANT_RATIO_TOL:
        bigger = other.label if mean > 1 else ref.label
        factor = mean if mean > 1 else 1 / mean
        notes.append(
            f"Standard errors differ by one constant factor ({factor:.6f}, larger in {bigger}) "
            "across all terms. That usually means the same variance estimator with a "
            "different small-sample (degrees-of-freedom) correction."
        )
        corrections = known_corrections(
            _first_known(ref.nobs, other.nobs),
            _first_known(ref.n_params, other.n_params, len(cmp.common_terms)),
            _first_known(ref.n_clusters, other.n_clusters),
        )
        for name, value in corrections.items():
            if abs(factor - value) / value <= CORRECTION_MATCH_TOL:
                notes.append(f"The factor equals {name}.")
                break
    else:
        notes.append(
            f"Standard-error ratios vary across terms ({low:.4f} to {high:.4f}), so the "
            "sources most likely use different variance estimators (for example iid vs "
            "heteroskedasticity-robust vs clustered) or cluster on different variables."
        )
    return notes


def compare_pair(reference: Result, other: Result, rtol: float = 1e-6, atol: float = 1e-10) -> Comparison:
    """Compare one source against the reference source."""
    other_terms = set(other.terms)
    reference_terms = set(reference.terms)
    common = [t for t in reference.terms if t in other_terms]

    estimate_diffs = {
        t: _relative_diff(reference.estimates[t], other.estimates[t]) for t in common
    }
    se_ratios = {}
    for t in common:
        base = reference.std_errors[t]
        se_ratios[t] = other.std_errors[t] / base if base != 0 else math.inf

    cmp = Comparison(
        reference=reference,
        other=other,
        common_terms=common,
        only_reference=[t for t in reference.terms if t not in other_terms],
        only_other=[t for t in other.terms if t not in reference_terms],
        estimate_diffs=estimate_diffs,
        se_ratios=se_ratios,
        estimates_match=all(
            _close(reference.estimates[t], other.estimates[t], rtol, atol) for t in common
        ),
        std_errors_match=all(
            _close(reference.std_errors[t], other.std_errors[t], rtol, atol) for t in common
        ),
    )
    cmp.notes = _explain(cmp)
    return cmp


def compare(results: Sequence[Result], rtol: float = 1e-6, atol: float = 1e-10) -> List[Comparison]:
    """Compare every result against the first one."""
    if len(results) < 2:
        raise ValueError("need at least two results to compare")
    labels = [r.label for r in results]
    if len(set(labels)) != len(labels):
        raise ValueError(f"result labels must be unique, got {labels}")
    reference = results[0]
    return [compare_pair(reference, other, rtol, atol) for other in results[1:]]
