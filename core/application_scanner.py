"""
ApplicationScanner — Production-grade app discovery using Windows Start Menu shortcuts.

Uses win32com to resolve .lnk shortcuts to their actual .exe paths.
Scored search: exact match (100) > prefix match (75) > substring match (50).
"""

import os


class ApplicationScanner:
    """
    Discovers installed applications by resolving .lnk shortcuts
    from Windows Start Menu folders using the WScript.Shell COM object.
    """

    def __init__(self):
        self.app_index: dict = {}
        self._scanned = False

    def _ensure_scanned(self):
        if self._scanned:
            return
        self._scanned = True
        try:
            self._scan_start_menu()
        except Exception as e:
            print(f"[ApplicationScanner] Scan error: {e}")

    def _scan_start_menu(self):
        paths = [
            r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs",
            os.path.expandvars(r"%AppData%\Microsoft\Windows\Start Menu\Programs"),
        ]

        try:
            import win32com.client
            shell = win32com.client.Dispatch("WScript.Shell")
        except ImportError:
            print("[ApplicationScanner] win32com not available — falling back to exe scan.")
            self._scan_exe_fallback()
            return

        for base in paths:
            if not os.path.exists(base):
                continue
            for root, _, files in os.walk(base):
                for file in files:
                    if not file.lower().endswith(".lnk"):
                        continue
                    full_path = os.path.join(root, file)
                    try:
                        shortcut = shell.CreateShortCut(full_path)
                        target = shortcut.Targetpath
                        if target and target.lower().endswith(".exe"):
                            display_name = os.path.splitext(file)[0]
                            key = display_name.lower()
                            self.app_index[key] = {
                                "display": display_name,
                                "path": target,
                            }
                    except Exception:
                        continue

        print(f"[ApplicationScanner] Indexed {len(self.app_index)} apps from Start Menu.")

    def _scan_exe_fallback(self):
        """Fallback: scan Program Files for .exe files if win32com unavailable."""
        scan_dirs = [r"C:\Program Files", r"C:\Program Files (x86)"]
        skip = {"uninstall", "setup", "installer", "update", "updater",
                "helper", "crash", "reporter", "elevated", "redistrib",
                "vcredist", "dxsetup"}
        found = {}
        for base in scan_dirs:
            if not os.path.isdir(base):
                continue
            for root, dirs, files in os.walk(base):
                depth = root[len(base):].count(os.sep)
                if depth >= 3:
                    dirs.clear()
                    continue
                for f in files:
                    if not f.lower().endswith(".exe"):
                        continue
                    if any(kw in f.lower() for kw in skip):
                        continue
                    display = os.path.splitext(f)[0]
                    key = display.lower()
                    if key not in found:
                        found[key] = {"display": display, "path": os.path.join(root, f)}
        self.app_index.update(found)
        print(f"[ApplicationScanner] Fallback indexed {len(self.app_index)} apps.")

    def search(self, query: str) -> list:
        """
        Scored search. Returns dicts sorted by relevance:
          100 = exact match, 75 = prefix match, 50 = substring match.
        """
        self._ensure_scanned()
        q = query.lower().strip()
        if not q:
            return []
        results = []
        for key, value in self.app_index.items():
            if key == q:
                score = 100
            elif key.startswith(q):
                score = 75
            elif q in key:
                score = 50
            else:
                continue
            results.append((score, value))
        results.sort(key=lambda x: -x[0])
        return [r[1] for r in results]

    def get_all(self) -> list:
        """Return all indexed apps sorted alphabetically."""
        self._ensure_scanned()
        return sorted(self.app_index.values(), key=lambda x: x["display"].lower())
