"""Shared test setup."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Lets tests/test_tithi_data.py import tithi_data without importing Home Assistant.
sys.path.insert(0, str(ROOT / "custom_components" / "hindu_tithi"))


if sys.platform == "win32":
    # Windows asyncio needs a local socketpair, which HA's harness would block.
    # Home Assistant does not support Windows; this only lets the tests run there.
    try:
        import pytest_socket
    except ImportError:
        pass
    else:
        pytest_socket.disable_socket = lambda *args, **kwargs: None
