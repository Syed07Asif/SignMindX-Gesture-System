"""
ApplicationScanner — core service.

Scans common Windows install directories ONCE at startup and caches
the results. Provides a sorted list of (display_name, path) tuples
that can be consumed by any UI component without repeated I/O.
"""

import os
from typing import List, Tuple


_SKIP_KEYWORDS = frozenset([
    "uninstall", "update", "setup", "installer", "helper",
    "crash", "reporter", "elevated", "launcher", "redistrib",
    "vcredist", "dxsetup", "directx", "register", "tmp"
])

_MAX_DEPTH = 3


class ApplicationScanner:
    """
    Discovers installed .exe applications on Windows.
    Call scan() once and cache the result — do NOT call repeatedly.
    """

    def __init__(self):
        self._cached: List[Tuple[str, str]] = []  # (display_name, full_path)
        self._scanned = False

    def scan(self) -> List[Tuple[str, str]]:
        """
        Return sorted list of (display_name, path) tuples.
        Results are cached — subsequent calls return immediately.
        """
        if self._scanned:
            return self._cached

        scan_dirs = [
            r"C:\Program Files",
            r"C:\Program Files (x86)",
            os.path.expandvars(r"%LOCALAPPDATA%"),
            r"C:\Windows\System32",
        ]

        found: dict = {}

        for base_dir in scan_dirs:
            if not os.path.isdir(base_dir):
                continue
            for root, dirs, files in os.walk(base_dir):
                # Limit scan depth to avoid crawling too deep
                depth = root[len(base_dir):].count(os.sep)
                if depth >= _MAX_DEPTH:
                    dirs.clear()
                    continue

                # Skip Python venv folders
                dirs[:] = [
                    d for d in dirs
                    if not d.lower() in ("scripts", "__pycache__", "site-packages", "venv", ".venv")
                ]

                for filename in files:
                    if not filename.lower().endswith(".exe"):
                        continue
                    name_lower = filename.lower()
                    if any(kw in name_lower for kw in _SKIP_KEYWORDS):
                        continue

                    display_name = os.path.splitext(filename)[0]
                    full_path = os.path.join(root, filename)
                    key = display_name.lower()
                    if key not in found:
                        found[key] = (display_name, full_path)

        self._cached = sorted(found.values(), key=lambda x: x[0].lower())
        self._scanned = True
        print(f"[AppScanner] Discovered {len(self._cached)} applications.")
        return self._cached

    def get_apps(self) -> List[Tuple[str, str]]:
        """Alias for scan() — returns cached results."""
        return self.scan()
