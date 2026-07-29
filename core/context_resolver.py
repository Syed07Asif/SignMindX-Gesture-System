import platform
import json
import os

def resolve_context(process_name: str, window_title: str) -> str:
    """
    Resolve application context based on process name and window title.
    Falls back to GLOBAL if no match found.
    """

    process_name = process_name.lower()
    window_title = window_title.lower() if window_title else ""

    path = "config/system_config.json"

    if not os.path.exists(path):
        return "GLOBAL"

    try:
        with open(path, "r") as f:
            data = json.load(f)
    except:
        return "GLOBAL"

    for ctx in data.get("contexts", []):

        ctx_id = ctx.get("id", "").upper()

        # Normalize process names
        proc_list = [p.lower() for p in ctx.get("process_names", [])]

        if process_name in proc_list:

            # If title keywords exist, validate
            title_keywords = [t.lower() for t in ctx.get("title_keywords", [])]

            if not title_keywords:
                return ctx_id

            for keyword in title_keywords:
                if keyword in window_title:
                    return ctx_id

    return "GLOBAL"


class ContextActionResolver:
    """
    Looks up the foreground window application context and resolves matching actions.
    Phase 1 & 2 Context Resolver Wrapper.
    """
    def __init__(self, config_manager=None):
        self._config_manager = config_manager
        self.last_logged_app = None
        # Throttle: only resolve context every 500ms and only on window change
        self._last_process = None
        self._last_title = None
        self._last_context = "GLOBAL"
        self._last_context_check = 0.0
        self._context_interval = 0.2  # seconds — check 5x/sec
        # Stability: only commit a context change after it holds for this long
        self._pending_context = "GLOBAL"
        self._pending_context_since = 0.0
        self._context_stability_window = 0.6  # seconds — snappy but flicker-proof

    def get_active_app(self) -> str:
        """
        Returns the resolved context ID for the current foreground window.
        - Re-resolves only when foreground window (process/title) actually changes.
        - Stability gate runs every interval tick so timer always accumulates.
        - Context change committed after candidate holds for _context_stability_window seconds.
        """
        import time
        now = time.time()

        # Fast path: not time to check yet
        if now - self._last_context_check < self._context_interval:
            return self._last_context

        self._last_context_check = now

        if platform.system() == "Windows":
            try:
                import psutil
                import win32process
                import win32gui

                hwnd = win32gui.GetForegroundWindow()
                if not hwnd:
                    return self._last_context

                # Skip floating status widget windows
                window_title = win32gui.GetWindowText(hwnd)
                if "SignMind Status" in window_title:
                    return self._last_context

                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                process = psutil.Process(pid)
                process_name = process.name().lower()
                window_title = window_title.lower()

                # Re-resolve only when foreground window actually changes
                window_changed = (
                    process_name != self._last_process or
                    window_title  != self._last_title
                )
                if window_changed:
                    self._last_process = process_name
                    self._last_title   = window_title
                    resolved = self._resolve_context_from_config(process_name, window_title)
                    print(f"[CTX DEBUG] process={process_name}, title={window_title[:60]!r}")

                    # Update candidate if different from current candidate
                    if resolved != self._pending_context:
                        self._pending_context = resolved
                        self._pending_context_since = now
                        # Already committed → instantly stable, no waiting needed
                        if resolved == self._last_context:
                            self._pending_context_since = 0.0

                # --- Stability gate: runs every tick regardless of window change ---
                if (self._pending_context_since > 0 and
                        self._pending_context != self._last_context):
                    elapsed = now - self._pending_context_since
                    if elapsed >= self._context_stability_window:
                        self._last_context = self._pending_context
                        self.last_logged_app = self._last_context
                        print(f"[CONTEXT] {self._last_context}")
                        self._pending_context_since = 0.0  # disarm

                return self._last_context

            except Exception as e:
                print(f"[CONTEXT ERROR] {e}")
                return self._last_context

        return self._last_context

    def _resolve_context_from_config(self, process_name: str, window_title: str) -> str:
        # ── 1. WEBSITE CONTEXTS (checked FIRST) ─────────────────────────
        website_path = "config/website_contexts.json"
        if os.path.exists(website_path):
            try:
                with open(website_path, "r") as f:
                    website_data = json.load(f)
                for ctx in website_data.get("contexts", []):
                    ctx_id = ctx.get("id", "").upper()

                    # Collect keywords from either schema (singular or plural)
                    title_keywords = []
                    if "title_keyword" in ctx:
                        title_keywords = [ctx["title_keyword"].lower()]
                    elif "title_keywords" in ctx:
                        title_keywords = [k.lower() for k in ctx["title_keywords"]]

                    # Validate browser/process match
                    proc_match = False
                    if "browser" in ctx:
                        proc_match = (ctx["browser"].lower() == process_name)
                    elif "process_names" in ctx:
                        proc_match = (process_name in [p.lower() for p in ctx["process_names"]])

                    if proc_match:
                        for keyword in title_keywords:
                            if keyword and keyword in window_title:
                                return ctx_id
            except Exception:
                pass

        # ── 2. APPLICATION CONTEXTS ──────────────────────────────────────
        app_path = "config/system_config.json"
        if os.path.exists(app_path):
            try:
                with open(app_path, "r") as f:
                    data = json.load(f)
                for ctx in data.get("contexts", []):
                    ctx_id = ctx.get("id", "").upper()
                    proc_list = [p.lower() for p in ctx.get("process_names", [])]
                    title_keywords = [t.lower() for t in ctx.get("title_keywords", [])]

                    if process_name in proc_list:
                        if title_keywords:
                            for keyword in title_keywords:
                                if keyword in window_title:
                                    return ctx_id
                        else:
                            return ctx_id
            except Exception:
                pass

        return "GLOBAL"

    def resolve_action(self, context_name: str, category: str, key: str) -> str:
        """
        category: 'static' | 'chain' | 'motion'
        key: gesture name OR motion direction OR chain sequence
        """
        # 1. Try context-specific mapping
        action_id = self.get_context_mapping(context_name, category, key)
        if action_id:
            return action_id

        # 2. Fallback to GLOBAL (or universal)
        fallback = self.get_context_mapping("GLOBAL", category, key)
        if fallback:
             return fallback
             
        # Support legacy "universal"
        return self.get_context_mapping("universal", category, key)

    def get_context_mapping(self, context_name: str, category: str, key: str) -> str:
        """
        Searches the corresponding JSON configurations for a matching action explicitly decoupled from engine memory.
        """
        if category == "static":
            path = "config/gestures.json"
            if os.path.exists(path):
                try:
                    with open(path, "r") as f:
                        mappings = json.load(f)
                    for m in mappings:
                        if m.get("gesture_id") == key and m.get("context", "universal").upper() == context_name.upper():
                            return m.get("action_id")
                except Exception:
                    pass
                    
        elif category == "chain":
            path = "config/gesture_chains.json"
            if os.path.exists(path):
                try:
                    with open(path, "r") as f:
                        data = json.load(f)
                        chains = data if isinstance(data, list) else data.get("chains", [])
                    
                    for c in chains:
                        seq = c.get("sequence", [])
                        seq_str = "->".join(seq) if isinstance(seq, list) else seq
                        if seq_str == key and c.get("context", "GLOBAL").upper() == context_name.upper():
                            return c.get("action_id")
                except Exception:
                    pass
                    
        elif category == "motion":
            # Motion contexts are inside actions.json under 'motion_mappings'
            path = "config/actions.json"
            if os.path.exists(path):
                try:
                    with open(path, "r") as f:
                        data = json.load(f)
                        mappings = data.get("motion_mappings", []) if isinstance(data, dict) else []
                    
                    for m in mappings:
                        ctx = m.get("context", "GLOBAL").upper()
                        # Allow exact match, or if chrome.exe exists map it to CHROME natively for legacy support
                        norm_ctx = "CHROME" if "CHROME" in ctx else ctx.replace(".EXE", "")
                        
                        if norm_ctx == context_name.upper():
                            if key in m:
                                return m[key]
                except Exception:
                    pass
                    
        return None

    def resolve_current_context(self) -> dict:
        """
        Manually requested full context dict for explicit captures.
        """
        import platform
        if platform.system() != "Windows":
            return {}

        import psutil
        import win32process
        import win32gui

        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd: return {}
            window_title = win32gui.GetWindowText(hwnd)
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process = psutil.Process(pid)
            process_name = process.name().lower()

            cleaned_title = window_title.split(" - ")[-1] if " - " in window_title else window_title
            
            context_dict = {
                "process_name": process_name,
                "window_title": window_title,
                "suggested_name": cleaned_title.title()
            }
            print("[CTX DEBUG] Returning context:", context_dict)
            return context_dict
        except Exception as e:
            print(f"[CTX ERROR] {e}")
            return {}
