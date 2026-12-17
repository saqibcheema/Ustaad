"""Ustaad backend package.

Subpackages are added as their phase starts (see PLAN.md §6):
prep (book prep), tutor (Pipecat bot), research, store (database), app (FastAPI).
"""

from importlib.metadata import version

__version__ = version("ustaad")
