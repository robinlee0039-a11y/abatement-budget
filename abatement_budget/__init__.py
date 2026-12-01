"""Exact, dependency-free grouped carbon-abatement optimization."""
from .core import Measure, Plan, InputError, StateLimitError, load_measures, frontier, optimize

__version__ = "1.0.0"
__all__ = ["Measure", "Plan", "InputError", "StateLimitError", "load_measures", "frontier", "optimize"]
