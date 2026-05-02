"""
Gesture matching and template storage module.
Handles loading, saving, and matching normalized gesture vectors.
"""

import json
import os
import math
import numpy as np
import time
from typing import List, Optional, Dict, Any, Tuple

# Path to the gesture templates file
TEMPLATES_FILE = os.path.join("config", "gesture_templates.json")


class GestureMatcher:
    """
    Manages gesture templates and performs matching against input vectors.
    """

    def __init__(self, config_path: str = TEMPLATES_FILE, threshold: float = 0.25) -> None:
        """
        Initialize the GestureMatcher.

        Args:
            config_path: Path to the JSON file storing gesture templates.
            threshold: Maximum Euclidean distance for a valid match.
        """
        self.config_path = config_path
        self.threshold = threshold
        self.debug_mode = False
        self.templates: List[Dict[str, Any]] = []
        self.cached_numpy_templates: Dict[str, List[np.ndarray]] = {}
        self.load_templates()

    def load_templates(self) -> None:
        """
        Load gesture templates from the JSON file.
        Creates the file if it doesn't exist or is corrupted.
        """
        if not os.path.exists(self.config_path):
            self.templates = []
            self._save_to_file()
            return

        try:
            with open(self.config_path, 'r') as f:
                data = json.load(f)
                
            if isinstance(data, dict) and "gestures" in data:
                self.templates = data["gestures"]
            elif isinstance(data, list):
                # Legacy format migration
                self.templates = data
                print("GestureMatcher: Loaded legacy template format.")
            else:
                print(f"GestureMatcher: Invalid data format in {self.config_path}. Resetting to empty list.")
                self.templates = []

            # Support multiple formats and cache numpy arrays
            self.cached_numpy_templates = {}
            for template in self.templates:
                gesture_id = template.get("id")
                if not gesture_id:
                    continue
                    
                arrays = []
                if "templates" in template:
                    arrays = template["templates"]
                elif "vectors" in template:
                    arrays = template["vectors"]
                elif "vector" in template:
                    arrays = [template["vector"]]
                    
                # Cache as numpy arrays upfront
                valid_arrays = [np.array(arr) for arr in arrays if len(arr) == 63]
                if valid_arrays:
                    self.cached_numpy_templates[gesture_id] = valid_arrays

        except json.JSONDecodeError:
            print(f"GestureMatcher: Corrupted JSON in {self.config_path}. Resetting to empty list.")
            self.templates = []
            self.cached_numpy_templates = {}
        except Exception as e:
            print(f"GestureMatcher: Error loading templates: {e}")
            self.templates = []
            self.cached_numpy_templates = {}

    def get_template(self, gesture_id: str) -> Optional[Dict[str, Any]]:
        for template in self.templates:
            if template.get("id") == gesture_id:
                return template
        return None

    def add_template(self, template_data: Dict[str, Any]) -> None:
        self.templates.append(template_data)

    def save(self) -> None:
        self._save_to_file()
        self.load_templates()

    MAX_STAGES = 5  # Authoritative 5-stage design

    def save_template(self, gesture_id: str, vector: List[float]) -> None:
        """
        Append a new stage vector to the gesture's template list.
        Enforces MAX_STAGES=5 cap.  Never overwrites previous stages.

        Args:
            gesture_id: Unique identifier for the gesture.
            vector: 63-float averaged stage vector.
        """
        if vector is None or len(vector) != 63:
            print("GestureMatcher: Invalid vector (must be 63D). Cannot save.")
            return

        vector_list = [float(x) for x in vector]
        timestamp = time.time()

        # Find existing entry
        existing_index = -1
        for i, tmpl in enumerate(self.templates):
            if tmpl.get("id") == gesture_id:
                existing_index = i
                break

        if existing_index >= 0:
            entry = self.templates[existing_index]
            # Migrate legacy key names
            if "vectors" in entry and "templates" not in entry:
                entry["templates"] = entry.pop("vectors")
            if "vector" in entry and "templates" not in entry:
                entry["templates"] = [entry.pop("vector")]
            entry.setdefault("templates", [])

            current_count = len(entry["templates"])
            if current_count >= self.MAX_STAGES:
                print(f"GestureMatcher: '{gesture_id}' already has {self.MAX_STAGES} stages. No-op.")
                return

            # APPEND — never overwrite
            entry["templates"].append(vector_list)
            entry["name"] = gesture_id
            entry["created_at"] = timestamp
            entry.setdefault("threshold", self.threshold)
            print(f"GestureMatcher: Appended stage {len(entry['templates'])}/{self.MAX_STAGES} for '{gesture_id}'.")
        else:
            # New gesture — start with this first stage
            self.templates.append({
                "id": gesture_id,
                "name": gesture_id,
                "templates": [vector_list],
                "threshold": self.threshold,
                "created_at": timestamp,
            })
            print(f"GestureMatcher: Created '{gesture_id}' with stage 1/{self.MAX_STAGES}.")

        self._save_to_file()
        self.load_templates()  # Rebuild numpy cache

    def _save_to_file(self) -> None:
        """Helper to write current templates to JSON file."""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            
            output = {"gestures": self.templates}
            with open(self.config_path, 'w') as f:
                json.dump(output, f, indent=4)
        except Exception as e:
            print(f"GestureMatcher: Error saving templates: {e}")

    def match(self, vector: List[float]) -> Tuple[Optional[str], float]:
        """
        Find the best matching gesture template for the input vector.

        Args:
            vector: Input gesture vector (list of 63 floats).

        Returns:
            Tuple[Optional[str], float]: (gesture_id, distance).
            gesture_id is None if no match found within threshold.
            distance is the computed Euclidean distance.
        """
        if vector is None or not self.cached_numpy_templates:
            return None, float('inf')

        # Convert input to numpy once
        input_vec = np.array(vector)
        
        best_match_id = None
        best_distance = float('inf')

        for template in self.templates:
            gesture_id = template.get("id")
            if not gesture_id or gesture_id not in self.cached_numpy_templates:
                continue

            # Check dynamic template-specific threshold
            template_threshold = template.get("threshold", self.threshold)
            cached_vectors = self.cached_numpy_templates[gesture_id]

            # Compute minimum distance among all stored vectors for this gesture ID
            for stored_vector in cached_vectors:
                distance = np.linalg.norm(input_vec - stored_vector)
                
                # If this is the absolute smallest distance we've seen globally
                if distance < best_distance:
                    best_distance = distance
                    # Validate against this specific gesture's threshold
                    if distance < template_threshold:
                        best_match_id = gesture_id
                    else:
                        best_match_id = None

        if self.debug_mode and best_distance != float('inf'):
            print(f"GestureMatcher [DEBUG]: Best match '{best_match_id}', distance {best_distance:.4f}")

        return best_match_id, best_distance
