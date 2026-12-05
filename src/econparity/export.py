"""Export a fitted Python model to econparity's CSV format.

Works with statsmodels results and pyfixest models without importing
either package: the model is recognised by the attributes it has.
"""

from __future__ import annotations

from typing import Any, Optional

from .results import write_csv


def _as_int(value: Any) -> Optional[int]:
    try:
        return None if value is None else int(round(float(value)))
    except (TypeError, ValueError):
        return None


def export(model: Any, path: str, n_clusters: Optional[int] = None) -> None:
    """Write ``model``'s coefficients and standard errors to ``path``.

    Supported:
    - statsmodels results (``.params``, ``.bse``, ``.nobs``)
    - pyfixest models (``.coef()``, ``.se()``)

    ``n_clusters`` can be given when the model does not record it.
    """
    if hasattr(model, "params") and hasattr(model, "bse"):
        params, ses = model.params, model.bse
        nobs = _as_int(getattr(model, "nobs", None))
        n_params = len(params)
    elif callable(getattr(model, "coef", None)) and callable(getattr(model, "se", None)):
        params, ses = model.coef(), model.se()
        nobs = _as_int(getattr(model, "_N", None))
        n_params = None  # pyfixest absorbs fixed effects, so len(coef) understates k
    else:
        raise TypeError(
            f"don't know how to export {type(model).__name__}; "
            "use econparity.write_csv() with the terms, estimates and std. errors"
        )

    terms = [str(t) for t in params.index]
    write_csv(
        path,
        terms,
        [float(params[t]) for t in params.index],
        [float(ses[t]) for t in params.index],
        nobs=nobs,
        n_clusters=n_clusters,
        n_params=n_params,
    )
