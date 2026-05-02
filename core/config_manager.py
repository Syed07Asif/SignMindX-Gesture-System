import json
import os

class RuntimeConfigManager:
    """
    Manages loading the actions.json natively and exposes motion mappings.
    """
    def __init__(self, config_path="config/actions.json"):
        self.config_path = config_path
        self._config = {}
        self.reload()

    def reload(self):
        """Dynamically reload the config file."""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        self._config = data
                    else:
                        # Fallback if somehow still a list
                        self._config = {"actions": data, "motion_mappings": []}
            except Exception as e:
                print(f"RuntimeConfigManager: Error loading {self.config_path}: {e}")
                self._config = {}
        else:
            self._config = {}

    def get_motion_mappings(self):
        """Retrieve motion macro mappings array dynamically."""
        return self._config.get("motion_mappings", [])
