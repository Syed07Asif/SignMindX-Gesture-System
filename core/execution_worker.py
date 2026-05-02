"""
Execution Worker Thread.
Handles the execution of actions in a separate thread to prevent blocking the UI or detection.
"""

from PySide6.QtCore import QThread, Signal, QMutex, QWaitCondition
from .action_executor import ActionExecutor
from .action_registry import Action


class ExecutionWorker(QThread):
    """
    Worker thread that executes actions sequentially.
    """
    action_completed = Signal(str)  # Emits action ID when done

    def __init__(self) -> None:
        super().__init__()
        self.executor = ActionExecutor()
        self.busy = False
        self._action = None
        self._mutex = QMutex()
        
        # Debounce constraints (Phase 7)
        self.last_executed_action_id = None
        self.last_execution_time = 0.0
        self.debounce_ms = 800.0

    def execute_action(self, action: Action) -> None:
        """
        Request execution of an action.
        Debounces repeated events to prevent UI thread freezing & macro spam.
        """
        import time
        current_time = time.time() * 1000
        
        self._mutex.lock()
        
        # Phase 7: Debounce Lock
        if action.id == self.last_executed_action_id:
            if current_time - self.last_execution_time < self.debounce_ms:
                self._mutex.unlock()
                return # Discard strictly identical gesture spam
                
        if self.busy:
            self._mutex.unlock()
            return

        self._action = action
        self.busy = True
        self.last_executed_action_id = action.id
        self.last_execution_time = current_time
        self._mutex.unlock()
        
        # Start thread execution
        self.start()

    def stop(self) -> None:
        """Stop the worker thread safely."""
        self.wait()

    def run(self) -> None:
        """Main execution loop for a single action."""
        if not self._action:
            self._mutex.lock()
            self.busy = False
            self._mutex.unlock()
            return

        try:
            # Action execution completed silently without spamming
            self.executor.execute(self._action)
            self.action_completed.emit(self._action.id)
        except Exception as e:
            print(f"Execution error: {e}")
        finally:
            self._mutex.lock()
            self.busy = False
            self._action = None
            self._mutex.unlock()

