# SignMindX — Gesture-Driven Operating Interface

SignMindX turns your webcam into a real-time gesture control layer for Windows. It watches your hand through MediaPipe, matches what it sees against gestures you've trained yourself, and fires keyboard shortcuts, mouse actions, app launches, or full macros — with the same gesture doing different things depending on which app or website is currently focused.

Built with **PySide6**, **OpenCV**, and **MediaPipe**.

---

## Features

- **Custom gesture training** — pose your hand, capture it, name it. No pre-baked gesture set to work around.
- **Three input modes:**
  - **Static** — one held pose → one action.
  - **Chain** — up to 5 static gestures performed in sequence → one action, enforced with strict prefix-matching and a timeout window so half-finished sequences don't misfire.
  - **Motion** — tracks the hand's centroid displacement over time for continuous input like scrolling or cursor movement, instead of matching a fixed pose.
- **Context-aware mapping** — the same gesture can mean different things in different apps. Priority order: app-specific mapping → global fallback.
- **One-shortcut context capture** — focus any app and press **Ctrl+Alt+C** to register its process name and window title as a new context, instantly available for mapping.
- **Actions library** — keyboard combos, mouse clicks/scroll, system app launches, and multi-step macros (launch → keystroke → typed text → delay → ...), all reusable across mappings.
- **Stability filtering** — an EMA smoothing pass plus majority-vote windowing over recent frames means one noisy/misread frame can't invalidate a pose you're actually holding steady.
- **State machine (READY / COOLDOWN / WAIT_RELEASE)** — prevents an action from double-firing while you're still holding the gesture that triggered it.
- **Floating status widget** — an optional always-on-top overlay showing engine state, active context, and confidence, so you can minimize the main window without losing visibility.
- **Emergency stop** — a global hotkey immediately halts the execution worker and releases any synthetically-held modifier keys, so a runaway macro can't lock up your keyboard.
- **Graph view** — visualize your gesture → context → action mappings.

---

## How it works

```
Camera → Landmark Extraction → Vectorization → Gesture Matching
       → Temporal/Stability Filtering → Mode Selection (Static/Chain/Motion)
       → Context Resolution → Action Mapping → Execution Worker
```

1. A dedicated camera thread continuously pulls BGR frames via OpenCV, decoupled from the GUI thread so a slow frame never freezes the interface.
2. MediaPipe extracts 21 3D hand landmarks per frame, flattened into a 63-value vector.
3. The vector is normalized (wrist translated to the origin, scaled to unit length) so the same gesture matches regardless of hand size or distance from the camera.
4. The live vector is compared against saved gesture templates using Euclidean distance; confidence is derived from how close the match is relative to the configured threshold.
5. An EMA smoothing pass and a majority-vote window over recent frames filter out single-frame misreads before a gesture is considered "confirmed."
6. Confirmed gestures drive a state machine (`READY` → `COOLDOWN` → `WAIT_RELEASE`) that stops one held pose from firing its action repeatedly, and separately drive static, chain (5-stage max, prefix-validated, timeout-bound), or motion handling.
7. In parallel, the context resolver polls the OS for the focused window's process name, so the gesture can be matched against an app-specific mapping first, falling back to a global one.
8. A matched (gesture, context) pair resolves to an Action from the registry, which is handed off to a separate **execution worker thread** — keeping blocking OS calls (keypresses, launching apps, macros) off the critical detection path.

---

## Requirements

- Windows 10 or later
- A webcam (720p/1080p)
- Python 3.11+
- A modern multi-core CPU (a dedicated GPU is optional, not required)

### Dependencies

```
PySide6
opencv-python
mediapipe
numpy
keyboard
pyautogui
pywin32
psutil
```

Install with:

```bash
pip install PySide6 opencv-python mediapipe numpy keyboard pyautogui pywin32 psutil
```

> **Note:** newer `mediapipe` releases (0.10.10+) broke the legacy `mp.solutions` API this project relies on for hand tracking. If you hit `AttributeError: module 'mediapipe' has no attribute 'solutions'`, install `mediapipe==0.10.9` instead.

---

## Getting Started

```bash
git clone https://github.com/Syed07Asif/SignMindX-Gesture-System.git
cd SignMindX-Gesture-System
pip install -r requirements.txt   # or the individual packages above
python main.py
```

### Train your first gesture

1. Open the **Gesture Library** tab → **Train New Gesture**.
2. Hold your hand steady in frame in the pose you want to capture.
3. Press **Spacebar** (or your configured trigger) to capture the landmark snapshot.
4. Name it and save.

### Map it to an action

1. Go to the **Actions** tab → **Create Action**.
2. Pick a context (a specific app, or **Global**).
3. Choose the input type — **Static**, **Chain**, or **Motion**.
4. Assign the gesture(s).
5. Define what it does (keystroke, app launch, macro, etc.) and save.

### Capture a new app context

Focus the app or window you care about and press **Ctrl+Alt+C** — it's logged and ready to map against immediately.

### Stop everything

**Ctrl+Alt+Shift+Esc** is the global emergency stop — it halts the execution worker and clears any stuck modifier keys.

---

## Project Structure

```
signmindxfinal/
├── main.py                        entry point
├── config/                        persisted state (JSON)
│   ├── actions.json                action definitions
│   ├── gestures.json                trained gesture templates
│   ├── gesture_chains.json          chain sequence definitions
│   ├── gesture_templates.json       raw captured landmark vectors
│   ├── motion_actions.json          motion-mode mappings
│   ├── website_captures.json        captured website contexts
│   ├── website_contexts.json        website context registry
│   ├── system_config.json           engine-level configuration
│   ├── system_settings.json         app preferences
│   └── capture_history.json         training/capture log
├── core/
│   ├── hand_detector.py             MediaPipe wrapper, landmark extraction
│   ├── detection_engine.py          main detection loop + state machine
│   ├── gesture_matcher.py           Euclidean matching, chain stage logic
│   ├── stability_filter.py          EMA smoothing + majority-vote windowing
│   ├── motion_detector.py           centroid displacement tracking
│   ├── context_resolver.py          active window/process detection
│   ├── application_scanner.py / app_scanner.py   installed-app discovery
│   ├── action_registry.py           action definitions + lookup
│   ├── chain_registry.py            chain sequence registry
│   ├── action_executor.py           runs keyboard/mouse/system/macro actions
│   ├── execution_worker.py          dedicated thread for action execution
│   ├── camera_manager.py            webcam lifecycle management
│   └── config_manager.py            JSON persistence layer
└── ui/
    ├── main_window.py                primary window + navigation
    ├── main_window_floating_extension.py
    ├── training_panel.py / training_window.py     gesture capture flow
    ├── gesture_library_page.py       manage trained gestures
    ├── action_builder_page.py        build keyboard/mouse/system/macro actions
    ├── configuration_page.py         engine settings (thresholds, timeouts)
    ├── context_manager_page.py / contexts_page.py  app/website context registry
    ├── graph_view_page.py            visual map of gesture→context→action
    ├── floating_status_widget.py     always-on-top engine status overlay
    ├── video_widget.py               live camera + landmark preview
    ├── animated_button.py / hover_filter.py         UI polish
    └── components/                   shared widgets (card, sidebar)
```

---

## Troubleshooting

| Issue | Fix |
|---|---|
| Camera fails to start | Make sure no other app (Zoom, Teams, browser tab) is holding the camera, and check Windows camera privacy permissions for desktop apps. |
| `mp.solutions` AttributeError | Downgrade to `mediapipe==0.10.9`. |
| Poor recognition accuracy | Improve lighting and avoid backgrounds close to your skin tone; retrain the gesture. |
| Actions not firing | Confirm the focused app matches the mapping's context, and check for chain prefix violations if using chain gestures. |

---

## Roadmap / Ideas

- Package as a standalone `.exe` via PyInstaller
- Import/export gesture + mapping profiles
- Per-gesture confidence threshold tuning from the UI
- Linux/macOS context-resolution backends

---

## License

Add your preferred license here (e.g. MIT).
