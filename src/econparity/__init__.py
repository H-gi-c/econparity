"""econparity: check that a regression gives the same answer in Stata, R and Python."""

from .compare import Comparison, compare, compare_pair
from .export import export
from .report import format_report
from .results import Result, read_csv, write_csv

__all__ = [
    "Comparison",
    "Result",
    "compare",
    "compare_pair",
    "export",
    "format_report",
    "read_csv",
    "write_csv",
]

__version__ = "0.1.0"
