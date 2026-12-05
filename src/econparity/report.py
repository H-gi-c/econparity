"""Plain-text report of a comparison."""

from __future__ import annotations

import textwrap
from typing import List, Sequence

from .compare import Comparison


def _num(value: float) -> str:
    return f"{value:.6g}"


def _section(cmp: Comparison) -> List[str]:
    ref, other = cmp.reference, cmp.other
    lines = [f"{other.label} vs {ref.label}", "-" * len(f"{other.label} vs {ref.label}")]

    status = "MATCH" if cmp.all_match else "DIFFERENT"
    lines.append(f"Result: {status}")
    lines.append(
        f"Terms compared: {len(cmp.common_terms)}"
        + (f" | only in {ref.label}: {', '.join(cmp.only_reference)}" if cmp.only_reference else "")
        + (f" | only in {other.label}: {', '.join(cmp.only_other)}" if cmp.only_other else "")
    )
    if cmp.common_terms:
        lines.append(f"Estimates: {'match' if cmp.estimates_match else 'differ'}"
                     f" (max relative difference {max(cmp.estimate_diffs.values()):.2e})")
        lines.append(f"Std. errors: {'match' if cmp.std_errors_match else 'differ'}")

        if not (cmp.estimates_match and cmp.std_errors_match):
            width = max(len("term"), *(len(t) for t in cmp.common_terms))
            header = (f"  {'term':<{width}}  {'est ' + ref.label:>16}  {'est ' + other.label:>16}"
                      f"  {'se ' + ref.label:>14}  {'se ' + other.label:>14}  {'se ratio':>9}")
            lines.append(header)
            for t in cmp.common_terms:
                lines.append(
                    f"  {t:<{width}}  {_num(ref.estimates[t]):>16}  {_num(other.estimates[t]):>16}"
                    f"  {_num(ref.std_errors[t]):>14}  {_num(other.std_errors[t]):>14}"
                    f"  {cmp.se_ratios[t]:>9.4f}"
                )

    if cmp.notes:
        lines.append("Why:")
        for note in cmp.notes:
            lines.extend(textwrap.wrap(note, width=88, initial_indent="  - ", subsequent_indent="    "))
    return lines


def format_report(comparisons: Sequence[Comparison]) -> str:
    reference = comparisons[0].reference
    sources = [reference] + [c.other for c in comparisons]
    lines = ["econparity report", "================="]
    for r in sources:
        extras = [f"N={r.nobs}" if r.nobs is not None else None,
                  f"G={r.n_clusters}" if r.n_clusters is not None else None]
        extra = ", ".join(e for e in extras if e)
        tag = " (reference)" if r is reference else ""
        lines.append(f"  {r.label}{tag}" + (f": {extra}" if extra else ""))
    for cmp in comparisons:
        lines.append("")
        lines.extend(_section(cmp))
    return "\n".join(lines)
