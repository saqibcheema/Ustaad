"""Smoke tests: prove the toolchain from Step 001 is wired correctly.

These do not test product behaviour (there is none yet). They fail loudly if
the venv uses the wrong Python, the package is not importable, or the pinned
Pipecat version drifted.
"""

import sys
from importlib.metadata import version

import ustaad

PINNED_PIPECAT_VERSION = "1.18.0"


def test_python_is_3_12() -> None:
    assert sys.version_info[:2] == (3, 12)


def test_ustaad_package_imports() -> None:
    assert ustaad.__version__ == version("ustaad")


def test_pipecat_is_pinned_version() -> None:
    import pipecat  # noqa: F401  (import must succeed)

    assert version("pipecat-ai") == PINNED_PIPECAT_VERSION
