"""Shared test setup."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Load tithi_data on its own so tests/test_tithi_data.py needs no Home Assistant.
# (Putting the integration folder on sys.path would let its calendar.py shadow
# the standard library's calendar module.)
_spec = importlib.util.spec_from_file_location(
    "tithi_data", ROOT / "custom_components" / "hindu_tithi" / "tithi_data.py"
)
_module = importlib.util.module_from_spec(_spec)
sys.modules["tithi_data"] = _module
_spec.loader.exec_module(_module)


if sys.platform == "win32":
    # Windows asyncio needs a local socketpair, which HA's harness would block.
    # Home Assistant does not support Windows; this only lets the tests run there.
    try:
        import pytest_socket
    except ImportError:
        pass
    else:
        pytest_socket.disable_socket = lambda *args, **kwargs: None
