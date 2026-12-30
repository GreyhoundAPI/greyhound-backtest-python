"""Test a rule for picking greyhound racing winners on past races. The engine is in :mod:`greyhound_backtest.engine` and needs no API."""

from ._version import __version__
from .engine import Call, Past, Race, Result, Runner, Start, best, report, run, verdict

__all__ = ["Call", "Past", "Race", "Result", "Runner", "Start", "best", "report", "run", "verdict", "__version__"]
