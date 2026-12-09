"""Let the Home Assistant test harness import on Windows (development only).

Home Assistant imports the Unix-only `fcntl` and `resource` modules at startup.
This writes do-nothing stand-ins into the current virtual environment so the
tests can run on Windows. CI runs on Linux and does not need this.

Usage (inside the activated test venv):
    python tools/windows_test_stubs.py
"""

import sys
import sysconfig
from pathlib import Path

STUBS = {
    "fcntl.py": '''"""Windows test-only stand-in for fcntl (lock calls are no-ops)."""
LOCK_EX = LOCK_NB = LOCK_UN = LOCK_SH = 0
def flock(*args, **kwargs): pass
def lockf(*args, **kwargs): pass
def fcntl(*args, **kwargs): return 0
''',
    "resource.py": '''"""Windows test-only stand-in for resource."""
RLIMIT_NOFILE = 7
RLIM_INFINITY = -1
def getrlimit(*args): return (8192, 8192)
def setrlimit(*args): pass
''',
}


def main() -> None:
    if sys.platform != "win32":
        raise SystemExit("Only needed on Windows.")
    if sys.prefix == sys.base_prefix:
        raise SystemExit("Activate the test virtual environment first.")
    site = Path(sysconfig.get_paths()["purelib"])
    for name, text in STUBS.items():
        (site / name).write_text(text, encoding="utf-8")
        print(f"Wrote {site / name}")


if __name__ == "__main__":
    main()
