"""
Action Executor module.
Executes actions defined in the ActionRegistry (keyboard, mouse, system).
"""

import subprocess
import threading
from typing import Dict, Any
import win32api
import win32con
import time

SCROLL_DELTA = 240
SCROLL_BURST = 2

try:
    import keyboard
    import pyautogui
except ImportError:
    print("ActionExecutor: 'keyboard' or 'pyautogui' not installed. Actions may fail.")
    keyboard = None
    pyautogui = None

from .action_registry import Action


class ActionExecutor:
    """
    Executes Action objects without blocking the main thread.
    """

    def execute(self, action: Action) -> None:
        """
        Execute the given action based on its type.
        This method should typically be called from a worker thread.
        """
        print(f"[EXEC] Action started: {action.id} ({action.type})")
        
        try:
            if action.type == "keyboard":
                self._execute_keyboard(action.payload)
            elif action.type == "mouse":
                self._execute_mouse(action.payload)
            elif action.type == "system":
                self._execute_system(action.payload)
            elif action.type == "macro":
                self._execute_macro(action.payload)
            else:
                print(f"[EXEC] Unknown action type: {action.type}")
        except Exception as e:
            print(f"[EXEC] Execution failed for {action.id}: {e}")
        
        print(f"[EXEC] Action finished: {action.id}")

    def _execute_macro(self, payload: Dict[str, Any]) -> None:
        """Execute a multi-step macro sequence by delegating to existing internal methods."""
        steps = payload.get("steps", [])
        if not steps:
            print("[MACRO] No steps defined in payload.")
            return

        for i, step in enumerate(steps):
            print(f"[MACRO] Executing step {i+1}/{len(steps)}: {step}")
            try:
                step_type = step.get("type", "")

                if "delay" in step and not step_type:
                    # Pure delay step: { "delay": 300 }
                    time.sleep(step.get("delay", 0) / 1000.0)

                elif step_type == "delay":
                    time.sleep(step.get("ms", 0) / 1000.0)

                elif step_type == "keyboard":
                    self._execute_keyboard(step)

                elif step_type == "mouse":
                    self._execute_mouse(step)

                elif step_type == "system":
                    self._execute_system(step)

                elif step_type == "launch":
                    # Support both "path" (new) and "app" (legacy) keys
                    app_path = step.get("path") or step.get("app", "")
                    if app_path:
                        import subprocess
                        subprocess.Popen(app_path, shell=True)
                        print(f"[MACRO] Launched: {app_path}")
                    else:
                        print("[MACRO] Launch step missing 'path' or 'app' key.")

                elif step_type == "type_text":
                    text = step.get("text", "")
                    if text and keyboard:
                        keyboard.write(text, delay=0.05)
                        print(f"[MACRO] Typed: {text!r}")
                    else:
                        print("[MACRO] type_text step missing 'text' or keyboard unavailable.")

                else:
                    print(f"[MACRO] Unknown step type: '{step_type}' — skipping")

            except Exception as e:
                print(f"[MACRO] Step {i+1} failed: {e} — continuing remaining steps")


    def _execute_keyboard(self, payload: Dict[str, Any]) -> None:
        """Handle keyboard actions."""
        if not keyboard:
            print("[EXEC] Keyboard module not available.")
            return

        keys = payload.get("keys")
        if not keys:
            print("[EXEC] No keys specified in payload.")
            return

        # keys can be a list ["ctrl", "c"] or string "ctrl+c"
        if isinstance(keys, list):
            hotkey = "+".join(keys)
        else:
            hotkey = str(keys)
            
        keyboard.press_and_release(hotkey)
        print(f"[EXEC] Keyboard: Pressed {hotkey}")

    def _execute_mouse(self, payload: Dict[str, Any]) -> None:
        """Handle mouse actions."""
        if not pyautogui:
            print("[EXEC] PyAutoGUI module not available.")
            return

        operation = payload.get("operation")
        
        if operation == "click":
            pyautogui.click()
        elif operation == "double_click":
            pyautogui.doubleClick()
        elif operation == "right_click":
            pyautogui.rightClick()
        elif operation == "scroll_up":
            for _ in range(SCROLL_BURST):
                win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, SCROLL_DELTA, 0)
        elif operation == "scroll_down":
            for _ in range(SCROLL_BURST):
                win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, -SCROLL_DELTA, 0)
        else:
            print(f"[EXEC] Unknown mouse operation: {operation}")
            return
            
        print(f"[EXEC] Mouse: {operation}")

    def _execute_system(self, payload: Dict[str, Any]) -> None:
        """Handle system command execution."""
        path = payload.get("path")
        command = payload.get("command")
        
        target = path or command
        if not target:
            print("[EXEC] No path or command specified in payload.")
            return

        # Run in a separate process
        subprocess.Popen(target, shell=True)
        print(f"[EXEC] System: Launched {target}")
