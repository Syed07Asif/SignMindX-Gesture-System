"""
Action Registry module.
Manages loading and retrieval of actions associated with gestures.
"""

import json
import os
from typing import Optional, Dict, Any, List, Tuple
from PySide6.QtCore import QObject, Signal

from core.chain_registry import ChainRegistry

# Path to the actions configuration files
ACTIONS_FILE = os.path.join("config", "actions.json")
GESTURES_FILE = os.path.join("config", "gestures.json")


class Action:
    """
    Represents an executable action.
    """
    def __init__(self, action_id: str, name: str, action_type: str, payload: Dict[str, Any]) -> None:
        self.id = action_id
        self.name = name
        self.type = action_type
        self.payload = payload

    def __repr__(self) -> str:
        return f"Action(id={self.id}, name={self.name}, type={self.type}, payload={self.payload})"


class ActionRegistry(QObject):
    """
    Registry for managing gesture-to-action mappings.
    """
    
    config_changed = Signal(dict)

    def __init__(self, actions_path: str = ACTIONS_FILE, gestures_path: str = GESTURES_FILE) -> None:
        super().__init__()
        self.actions_path = actions_path
        self.gestures_path = gestures_path
        
        # In-memory dictionaries and lists representing the Single Source of Truth
        self.actions: Dict[str, Action] = {}
        self.static_mappings: Dict[Tuple[str, str], str] = {} # Map (gesture_id, context) -> action_id
        self.chain_mappings: List[dict] = []
        self.motion_mappings: List[dict] = []
        self.gestures: List[dict] = []
        self.contexts: List[dict] = []
        self.website_captures: List[dict] = []
        
        self.chain_registry = ChainRegistry()
        
        # Load ALL JSONs ONCE at startup
        self._load_all()

    def reload(self) -> None:
        """DEPRECATED: Left for compatibility during transition. Do not call directly anymore."""
        self._load_all()
        
    def _load_all(self) -> None:
        """Internal master load function. Loads all configurations into memory."""
        self.load_actions_and_motion()
        self.load_static_mappings()
        self.load_chain_mappings()
        self.load_gestures_templates()
        self.load_contexts()
        self.load_website_captures()

    def load_actions_and_motion(self) -> None:
        """Load actions and motion mappings from actions.json."""
        self.actions.clear()
        self.motion_mappings.clear()
        if not os.path.exists(self.actions_path):
            self._create_default_actions()
            return

        try:
            with open(self.actions_path, 'r') as f:
                data = json.load(f)
                
            if isinstance(data, dict):
                self.motion_mappings = data.get("motion_mappings", [])
                actions_data = data.get("actions", [])
            else:
                actions_data = data if isinstance(data, list) else []
                
            self._parse_actions(actions_data)
        except Exception as e:
            print(f"ActionRegistry: Error loading actions: {e}")

    def load_static_mappings(self) -> None:
        """Load gesture-to-action static mappings from gestures.json."""
        self.static_mappings.clear()
        if not os.path.exists(self.gestures_path):
            self._create_default_gestures()
            return

        try:
            with open(self.gestures_path, 'r') as f:
                data = json.load(f)
                
            if isinstance(data, dict) and "gestures" in data:
                data = data["gestures"]
                
            if isinstance(data, list):
                for item in data:
                    gesture_id = item.get("gesture_id")
                    action_id = item.get("action_id")
                    context = str(item.get("context", "GLOBAL")).upper()
                    if context == "UNIVERSAL": context = "GLOBAL"

                    if not gesture_id or not action_id: continue
                    if action_id not in self.actions: continue

                    self.static_mappings[(gesture_id, context)] = action_id
        except Exception as e:
            print(f"ActionRegistry: Error loading mapping: {e}")

    def load_chain_mappings(self) -> None:
        self.chain_mappings.clear()
        path = "config/gesture_chains.json"
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                self.chain_mappings = data.get("chains", []) if isinstance(data, dict) else data
            except Exception as e: print(f"ActionRegistry: Error loading chains: {e}")

    def load_gestures_templates(self) -> None:
        self.gestures.clear()
        path = "config/gesture_templates.json"
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                self.gestures = data.get("gestures", []) if isinstance(data, dict) else data
            except Exception as e: print(f"ActionRegistry: Error loading gesture templates: {e}")

    def load_contexts(self) -> None:
        self.contexts.clear()
        sys_path = "config/system_config.json"
        if os.path.exists(sys_path):
            try:
                with open(sys_path, "r") as f:
                    self.contexts.extend(json.load(f).get("contexts", []))
            except Exception: pass
            
        web_path = "config/website_contexts.json"
        if os.path.exists(web_path):
            try:
                with open(web_path, "r") as f:
                    self.contexts.extend(json.load(f).get("contexts", []))
            except Exception: pass

    def load_website_captures(self) -> None:
        self.website_captures.clear()
        path = "config/website_captures.json"
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    self.website_captures = json.load(f).get("captures", [])
            except Exception: pass

    def _parse_actions(self, data: List[Dict[str, Any]]) -> None:
        """Parse raw JSON data into Action objects."""
        for item in data:
            action_id = item.get("id")
            action_name = item.get("name", action_id)
            action_type = item.get("type")
            payload = item.get("payload")

            if action_type == "keyboard" and isinstance(payload, dict):
                keys = payload.get("keys", [])
                corrected = []
                for k in keys:
                    if k == "ctl":
                        corrected.append("ctrl")
                    else:
                        corrected.append(k)
                payload["keys"] = corrected

            if action_id and action_type and payload:
                action = Action(action_id, action_name, action_type, payload)
                self.actions[action_id] = action

    def _create_default_actions(self) -> None:
        """Create a default actions configuration file in the new list format."""
        default_actions = [
            {
                "id": "space_action",
                "name": "Press Space",
                "type": "keyboard",
                "payload": {"keys": ["space"]}
            }
        ]
        try:
            os.makedirs(os.path.dirname(self.actions_path), exist_ok=True)
            with open(self.actions_path, 'w') as f:
                json.dump(default_actions, f, indent=4)
            print(f"ActionRegistry: Created default actions file at {self.actions_path}")
            self._parse_actions(default_actions)
        except Exception as e:
            print(f"ActionRegistry: Error creating default actions config: {e}")

    def _create_default_gestures(self) -> None:
        """Create a default gestures configuration file."""
        default_mapping = [
            {
                "gesture_id": "test_pose",
                "action_id": "space_action",
                "context": "universal"
            }
        ]
        try:
            os.makedirs(os.path.dirname(self.gestures_path), exist_ok=True)
            with open(self.gestures_path, 'w') as f:
                json.dump(default_mapping, f, indent=4)
            print(f"ActionRegistry: Created default mapping file at {self.gestures_path}")
            # Ensure safe load since default assumes space_action exists
            for item in default_mapping:
                self.static_mappings[(item["gesture_id"], "GLOBAL")] = item["action_id"]
        except Exception as e:
            print(f"ActionRegistry: Error creating default mapping config: {e}")

    def get_all_actions(self) -> List[Action]:
        """Return all registered actions."""
        return list(self.actions.values())

    def get_action(self, action_id: str) -> Optional[Action]:
        """Retrieve an action by its unique ID."""
        return self.actions.get(action_id)
        
    def get_action_name(self, action_id: str) -> str:
        action = self.get_action(action_id)
        return action.name if action else "Unknown"
        
    def get_action_id_by_name(self, name: str) -> Optional[str]:
        for action in self.actions.values():
            if action.name == name:
                return action.id
        return None

    def get_action_by_gesture(self, gesture_id: str) -> Optional[Action]:
        """Backward compatibility helper (Not used natively for context resolutions)"""
        return self.get_action_by_gesture_with_context(gesture_id, "GLOBAL")

    def resolve_chain_action(self, sequence: list, context: str) -> Optional[Action]:
        """Resolve a chain action by matching sequence + context with GLOBAL fallback."""
        c_upper = context.upper()
        # Priority 1: exact context match
        for chain in self.chain_mappings:
            if chain.get("sequence") == sequence and chain.get("context", "GLOBAL").upper() == c_upper:
                action = self.get_action(chain["action_id"])
                if action:
                    print(f"[DEBUG] Chain resolved to action: {action.name} (context: {c_upper})")
                    return action
        # Priority 2: GLOBAL fallback
        for chain in self.chain_mappings:
            if chain.get("sequence") == sequence and chain.get("context", "GLOBAL").upper() == "GLOBAL":
                action = self.get_action(chain["action_id"])
                if action:
                    print(f"[DEBUG] Chain resolved to action: {action.name} (GLOBAL fallback)")
                    return action
        print(f"[ERROR] Chain action not found for sequence: {sequence}, context: {c_upper}")
        return None

    def get_action_by_gesture_with_context(self, gesture_id: str, context: str):
        """
        Resolve action by priority order:
        1. Chain with context  (gesture_id is "five->peace" for chains)
        2. Static with context
        3. Motion with context
        4. Chain GLOBAL (handled inside resolve_chain_action)
        5. Static GLOBAL
        6. Motion GLOBAL
        """
        c_upper = context.upper()

        # 1 & 4. Chain resolution — gesture_id uses "->" separator for chain sequences
        if "->" in gesture_id:
            sequence = gesture_id.split("->")
            return self.resolve_chain_action(sequence, c_upper)

        # 2. Static with context
        action_id = self.static_mappings.get((gesture_id, c_upper))
        if action_id: return self.get_action(action_id)

        # 3. Motion with context
        motion_maps = self.get_motion_mappings()
        for m in motion_maps:
             if m.get("context", "").upper() == c_upper:
                  if gesture_id in ["LEFT", "RIGHT", "UP", "DOWN"]:
                       action_id = m.get(gesture_id)
                       if action_id: return self.get_action(action_id)

        # 5. Static GLOBAL
        action_id = self.static_mappings.get((gesture_id, "GLOBAL"))
        if action_id: return self.get_action(action_id)

        # 6. Motion GLOBAL
        for m in motion_maps:
             if m.get("context", "").upper() == "GLOBAL":
                  if gesture_id in ["LEFT", "RIGHT", "UP", "DOWN"]:
                       action_id = m.get(gesture_id)
                       if action_id: return self.get_action(action_id)

        return None

    def get_static_mappings(self):
        return {
            (gesture_id, ctx): action_id
            for (gesture_id, ctx), action_id in self.static_mappings.items()
        }

    def get_all_gesture_ids(self) -> List[str]:
        """Return gesture IDs from gesture_templates.json — single source of truth."""
        return [g.get("id") for g in self.gestures if g.get("id")]

    def rename_gesture(self, gesture_id: str, new_name: str) -> None:
        """Rename a gesture. Updates in-memory and rewrites gesture_templates.json."""
        for g in self.gestures:
            if g["id"] == gesture_id:
                g["name"] = new_name
                break
        try:
            with open("config/gesture_templates.json", "w") as f:
                json.dump({"gestures": self.gestures}, f, indent=4)
        except Exception as e:
            print(f"ActionRegistry: Error renaming gesture: {e}")
        self.config_changed.emit({"type": "gesture"})

    def delete_gesture(self, gesture_id: str) -> None:
        """Cascade-delete: removes from templates, static mappings, and chain mappings."""
        # 1. Remove gesture template
        self.gestures = [g for g in self.gestures if g.get("id") != gesture_id]

        # 2. Remove from static mappings
        self.static_mappings = {
            k: v for k, v in self.static_mappings.items()
            if k[0] != gesture_id
        }

        # 3. Remove from chain mappings (any chain containing this gesture)
        self.chain_mappings = [
            c for c in self.chain_mappings
            if gesture_id not in c.get("sequence", [])
        ]

        # 4. Rewrite gesture_templates.json
        try:
            with open("config/gesture_templates.json", "w") as f:
                json.dump({"gestures": self.gestures}, f, indent=4)
        except Exception as e:
            print(f"ActionRegistry: Error rewriting gesture templates: {e}")

        # 5. Rewrite gestures.json (static mappings)
        try:
            all_mappings = []
            for (g_id, ctx), a_id in self.static_mappings.items():
                all_mappings.append({"gesture_id": g_id, "context": ctx, "action_id": a_id})
            with open(self.gestures_path, "w") as f:
                json.dump(all_mappings, f, indent=4)
        except Exception as e:
            print(f"ActionRegistry: Error rewriting gestures: {e}")

        # 6. Rewrite gesture_chains.json
        try:
            with open("config/gesture_chains.json", "w") as f:
                json.dump({"chains": self.chain_mappings}, f, indent=4)
        except Exception as e:
            print(f"ActionRegistry: Error rewriting chains: {e}")

        print(f"ActionRegistry: Deleted gesture '{gesture_id}' + cascaded all mappings.")
        self.config_changed.emit({"type": "gesture"})
        self.config_changed.emit({"type": "chain"})

    def get_all_chain_mappings(self):
        return self.chain_mappings

    def get_motion_mappings(self):
        return self.motion_mappings

    def save_action(self, action_dict: Dict[str, Any]) -> None:
        """
        Save or update an action to the configuration file.
        Expects a dictionary with 'id', 'name', 'type', and 'payload'.
        """
        action_id = action_dict.get("id")
        if not action_id:
            print("ActionRegistry: Cannot save action without an ID.")
            return

        # Update running memory
        self.actions[action_id] = Action(
            action_id=action_id,
            name=action_dict.get("name", action_id),
            action_type=action_dict.get("type", "unknown"),
            payload=action_dict.get("payload", {})
        )

        # Write to JSON
        try:
             all_actions = []
             for act in self.actions.values():
                 all_actions.append({
                     "id": act.id,
                     "name": act.name,
                     "type": act.type,
                     "payload": act.payload
                 })

             output_data = {
                 "actions": all_actions,
                 "motion_mappings": self.motion_mappings
             }

             with open(self.actions_path, 'w') as f:
                 json.dump(output_data, f, indent=4)
             print(f"ActionRegistry: Saved action '{action_id}'.")
             self.config_changed.emit({"type": "action"})
        except Exception as e:
             print(f"ActionRegistry: Error saving action to file: {e}")

    def delete_action(self, action_id: str) -> bool:
        """
        Delete an action from the registry and configuration file.
        Also removes any gesture mappings that point to it securely returning True on success.
        """
        if action_id not in self.actions:
            print(f"ActionRegistry: Action '{action_id}' not found. Cannot delete.")
            return False

        # Remove from running memory
        del self.actions[action_id]

        # Scrub motion mappings
        for m in self.motion_mappings:
            for dir_key in ["UP", "DOWN", "LEFT", "RIGHT"]:
                if m.get(dir_key) == action_id:
                    m[dir_key] = ""

        # Write actions to JSON
        try:
             all_actions = []
             for act in self.actions.values():
                 all_actions.append({
                     "id": act.id,
                     "name": act.name,
                     "type": act.type,
                     "payload": act.payload
                 })

             output_data = {
                 "actions": all_actions,
                 "motion_mappings": self.motion_mappings
             }

             with open(self.actions_path, 'w') as f:
                 json.dump(output_data, f, indent=4)
             print(f"ActionRegistry: Deleted action '{action_id}'.")
        except Exception as e:
             print(f"ActionRegistry: Error saving deleted actions to file: {e}")

        # Scrub gestures pointing to this action
        keys_to_delete = [
            key for key, mapped_action_id in self.static_mappings.items() 
            if mapped_action_id == action_id
        ]
        
        if keys_to_delete:
            for k in keys_to_delete:
                del self.static_mappings[k]
                
            # Rewrite gestures.json
            try:
                all_mappings = []
                for (gesture_id, ctx), a_id in self.static_mappings.items():
                    all_mappings.append({
                        "gesture_id": gesture_id,
                        "action_id": a_id,
                        "context": ctx
                    })
                with open(self.gestures_path, 'w') as f:
                    json.dump(all_mappings, f, indent=4)
                print(f"ActionRegistry: Cleaned up {len(keys_to_delete)} orphaned gesture mappings.")
            except Exception as e:
                print(f"ActionRegistry: Error saving scrubbed gestures to file: {e}")

        # Scrub chain mappings pointing to this action
        new_chain_mappings = [c for c in self.chain_mappings if c.get("action_id") != action_id]
        if len(new_chain_mappings) != len(self.chain_mappings):
            self.chain_mappings = new_chain_mappings
            try:
                with open("config/gesture_chains.json", "w") as f:
                    json.dump({"chains": self.chain_mappings}, f, indent=4)
                print("ActionRegistry: Cleaned up orphaned chain mappings.")
            except Exception as e:
                print(f"ActionRegistry: Error saving scrubbed chains: {e}")
                
        self.config_changed.emit({"type": "action"})
        return True

    def save_chain_mapping(self, sequence: list, context: str, action_id: str) -> None:
        chains_path = "config/gesture_chains.json"
        
        # Memory Update
        new_chains = [
            c for c in self.chain_mappings
            if not (c.get("sequence") == sequence and c.get("context", "GLOBAL").upper() == context.upper())
        ]
        new_chains.append({
            "sequence": sequence,
            "context": context.upper(),
            "action_id": action_id
        })
        self.chain_mappings = new_chains
        
        # Save JSON
        try:
            with open(chains_path, "r") as f: data = json.load(f)
        except Exception: data = {"chains": []}
            
        if isinstance(data, dict): data["chains"] = self.chain_mappings
        else: data = self.chain_mappings
            
        with open(chains_path, "w") as f: json.dump(data, f, indent=4)
        self.config_changed.emit({"type": "chain"})

    def delete_chain_mapping(self, sequence: list, context: str) -> None:
        chains_path = "config/gesture_chains.json"
        
        # Memory Update
        self.chain_mappings = [
            c for c in self.chain_mappings
            if not (c.get("sequence") == sequence and c.get("context", "GLOBAL").upper() == context.upper())
        ]
        
        # Save JSON
        try:
            with open(chains_path, "r") as f: data = json.load(f)
        except Exception: data = {"chains": []}
            
        if isinstance(data, dict): data["chains"] = self.chain_mappings
        else: data = self.chain_mappings
            
        with open(chains_path, "w") as f: json.dump(data, f, indent=4)
        self.config_changed.emit({"type": "chain"})

    def save_static_mapping(self, gesture_id: str, context: str, action_id: str) -> None:
        path = "config/gestures.json"
        
        # Memory Update
        self.static_mappings[(gesture_id, context.upper())] = action_id
        
        # Save JSON
        all_mappings = []
        for (g_id, ctx), a_id in self.static_mappings.items():
            all_mappings.append({
                "gesture_id": g_id,
                "context": ctx,
                "action_id": a_id
            })
            
        with open(path, "w") as f:
            json.dump(all_mappings, f, indent=4)
            
        print(f"[REGISTRY] Static mapping saved: {gesture_id} -> {action_id} (ctx={context})")
        self.config_changed.emit({"type": "static_map"})

    def delete_static_mapping(self, gesture_id: str, context: str) -> None:
        path = "config/gestures.json"
        
        # Memory Update
        key = (gesture_id, context.upper())
        if key in self.static_mappings:
            del self.static_mappings[key]
        
        # Save JSON
        all_mappings = []
        for (g_id, ctx), a_id in self.static_mappings.items():
            all_mappings.append({
                "gesture_id": g_id,
                "context": ctx,
                "action_id": a_id
            })
            
        with open(path, "w") as f:
            json.dump(all_mappings, f, indent=4)

        print(f"[REGISTRY] Static mapping deleted: {gesture_id} (ctx={context})")
        self.config_changed.emit({"type": "static_map"})

    def save_motion_mapping(self, context: str, direction: str, action_id: str) -> None:
        path = "config/actions.json"
        
        # Memory Update
        target_map = next((m for m in self.motion_mappings if m.get("context", "GLOBAL").upper() == context.upper()), None)
        if not target_map:
            target_map = {"context": context.upper()}
            self.motion_mappings.append(target_map)
            
        if action_id:
            target_map[direction] = action_id
        elif direction in target_map:
            del target_map[direction]
            
        # JSON Output
        try:
             all_actions = [{"id": act.id, "name": act.name, "type": act.type, "payload": act.payload} for act in self.actions.values()]
             output_data = {"actions": all_actions, "motion_mappings": self.motion_mappings}
             with open(path, "w") as f: json.dump(output_data, f, indent=4)
        except Exception as e: print(f"Error saving motion mapping: {e}")
            
        self.config_changed.emit({"type": "motion"})

    def delete_chain_mapping(self, sequence: list, context: str) -> None:
        """Central proxy to chain registry deletion. Removes memory mismatch."""
        success = self.chain_registry.delete_chain_by_sequence_and_context(sequence, context)
        if success:
            # Memory Update
            self.chain_mappings = self.chain_registry.get_all_chains()
            self.config_changed.emit({"type": "chain"})

    def delete_motion_mapping(self, context: str) -> None:
        path = "config/actions.json"
        
        # Memory Update
        self.motion_mappings = [m for m in self.motion_mappings if m.get("context", "GLOBAL").upper() != context.upper()]
        
        # JSON Output
        try:
             all_actions = [{"id": act.id, "name": act.name, "type": act.type, "payload": act.payload} for act in self.actions.values()]
             output_data = {"actions": all_actions, "motion_mappings": self.motion_mappings}
             with open(path, "w") as f: json.dump(output_data, f, indent=4)
        except Exception as e: print(f"Error deleting motion mapping: {e}")
        
        self.config_changed.emit({"type": "motion"})

    def save_gesture(self, gesture_id: str, name: str) -> None:
        path = "config/gesture_templates.json"

        # ---- Reload from disk first to preserve template vectors ----
        # GestureMatcher already wrote vectors; we must NOT overwrite them.
        try:
            if os.path.exists(path):
                with open(path, "r") as f:
                    disk_data = json.load(f)
                disk_gestures = disk_data.get("gestures", []) if isinstance(disk_data, dict) else []
            else:
                disk_gestures = []
        except Exception:
            disk_gestures = list(self.gestures)  # fallback to memory

        # ---- Upsert id+name only; leave all other keys (templates, etc.) intact ----
        updated = False
        for g in disk_gestures:
            if g.get("id") == gesture_id:
                g["name"] = name  # only update the display name
                updated = True
                break
        if not updated:
            disk_gestures.append({"id": gesture_id, "name": name})

        # ---- Write merged result ----
        try:
            with open(path, "w") as f:
                json.dump({"gestures": disk_gestures}, f, indent=4)
        except Exception as e:
            print(f"ActionRegistry: Failed to save gesture: {e}")
            return

        # ---- Sync in-memory state from the merged list ----
        self.gestures = disk_gestures

        print(f"[REGISTRY] Gesture saved: {gesture_id} (name={name})")

        # ---- Emit AFTER memory and JSON are synchronized ----
        self.config_changed.emit({"type": "gesture"})


    def save_context(self, context_type: str, ctx_data: dict) -> None:
        path = "config/website_contexts.json" if context_type == "Website" else "config/system_config.json"
        
        # File operations
        config_data = {"contexts": []}
        if os.path.exists(path):
            try:
                with open(path, "r") as f: config_data = json.load(f)
            except Exception: pass
            
        contexts_list = config_data.get("contexts", [])
        found = False
        for c in contexts_list:
            if c["id"] == ctx_data["id"]:
                c.update(ctx_data)
                found = True
                break
        if not found: contexts_list.append(ctx_data)
        config_data["contexts"] = contexts_list
        
        with open(path, "w") as f: json.dump(config_data, f, indent=4)
        
        # Sync Memory
        self.load_contexts()
        self.config_changed.emit({"type": "context"})

    def delete_context(self, context_id: str, context_type: str) -> None:
        path = "config/website_contexts.json" if context_type == "Website" else "config/system_config.json"
        if not os.path.exists(path): return
        
        with open(path, "r") as f: data = json.load(f)
        data["contexts"] = [c for c in data.get("contexts", []) if c["id"] != context_id]
        with open(path, "w") as f: json.dump(data, f, indent=4)
            
        self.load_contexts()
        self.config_changed.emit({"type": "context"})

    def get_all_gestures(self) -> List[Tuple[str, str]]:
        return [(g.get("id"), g.get("name", g.get("id"))) for g in self.gestures if g.get("id")]

    def get_all_gesture_ids(self) -> List[str]:
        """Return gesture IDs from gesture_templates.json (not static mappings)."""
        return [g.get("id") for g in self.gestures if g.get("id")]

    def get_all_static_mappings(self):
        return self.get_static_mappings()
        
    def get_all_chain_mappings(self):
        return self.chain_mappings
        
    def get_all_motion_mappings(self):
        return self.get_motion_mappings()
        
    def get_all_contexts(self):
        results = [("GLOBAL", "System")]
        for c in self.contexts:
            ctype = "Website" if "url_pattern" in c or "domain" in c else "Application"
            results.append((c["id"], ctype))
        return results

    def get_website_captures(self):
        return self.website_captures

    def save_website_capture(self, process_name: str, window_title: str) -> None:
        # Avoid direct generic website writes here unless required for hotkeys 
        # (This remains consistent with UI hotkey triggers)
        path = "config/website_captures.json"
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Memory operation
        new_entry = {
            "process_name": process_name,
            "window_title": window_title,
            "timestamp": timestamp
        }
        if new_entry not in self.website_captures:
            self.website_captures.append(new_entry)

        try:
             with open(path, "w") as f:
                 json.dump({"captures": self.website_captures}, f, indent=4)
        except Exception: pass
        self.config_changed.emit({"type": "capture"})

    def add_website_capture(self, context_data: dict):
        print("[REGISTRY DEBUG] add_website_capture called with:", context_data)

        if not context_data:
            print("[REGISTRY DEBUG] No context data received. Aborting.")
            return

        # Normalize schema
        process_name = context_data.get("process_name") or context_data.get("process")
        window_title = context_data.get("window_title") or context_data.get("title")

        if not process_name or not window_title:
            print("[REGISTRY DEBUG] Missing process_name or window_title. Aborting save.")
            return

        import time
        import os
        new_entry = {
            "process_name": process_name,
            "window_title": window_title,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

        print("[REGISTRY DEBUG] Normalized entry:", new_entry)

        # Ensure capture list exists
        if not hasattr(self, "website_captures"):
            self.website_captures = []

        # Duplicate check
        exists = any(
            e.get("process_name") == new_entry["process_name"] and
            e.get("window_title") == new_entry["window_title"]
            for e in self.website_captures
        )

        if exists:
            print("[REGISTRY DEBUG] Duplicate detected. Skipping.")
            return

        self.website_captures.append(new_entry)

        # Write JSON
        path = "config/website_captures.json"
        os.makedirs(os.path.dirname(path), exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            json.dump({"captures": self.website_captures}, f, indent=4)

        print("[REGISTRY DEBUG] Capture saved to JSON.")

        self.config_changed.emit({"type": "capture"})

    # ── Context CRUD (Phase 2) ─────────────────────────────────────────────

    def is_context_name_taken(self, name: str, exclude_id: str = "") -> bool:
        """Case-insensitive uniqueness check across ALL contexts."""
        name_lower = name.strip().lower()
        for c in self.contexts:
            if c.get("id", "").lower() == name_lower and c.get("id", "") != exclude_id:
                return True
        return name_lower == "global"

    def add_context(self, display_name: str, process_name: str) -> bool:
        """Create a new manual Application context. Returns False if name is taken."""
        ctx_id = display_name.strip()
        if self.is_context_name_taken(ctx_id):
            return False
        ctx_data = {
            "id": ctx_id,
            "name": ctx_id,
            "process_names": [process_name.strip()],
            "type": "application"
        }
        self.save_context("Application", ctx_data)
        return True

    def rename_context(self, old_id: str, new_id: str) -> bool:
        """Rename a context and cascade rename across all mappings. Returns False if new name taken."""
        new_id = new_id.strip()
        if self.is_context_name_taken(new_id, exclude_id=old_id):
            return False
        old_upper = old_id.upper()
        new_upper = new_id.upper()

        # --- Rename in contexts list (in memory) ---
        renamed = False
        for c in self.contexts:
            if c.get("id") == old_id:
                c["id"] = new_id
                c["name"] = new_id
                renamed = True
                break
        if not renamed:
            return False

        # --- Cascade: static_mappings ---
        new_static = {}
        for (g_id, ctx), a_id in self.static_mappings.items():
            new_ctx = new_upper if ctx == old_upper else ctx
            new_static[(g_id, new_ctx)] = a_id
        self.static_mappings = new_static

        # --- Cascade: chain_mappings ---
        for cm in self.chain_mappings:
            if cm.get("context", "GLOBAL").upper() == old_upper:
                cm["context"] = new_upper

        # --- Cascade: motion_mappings ---
        for mm in self.motion_mappings:
            if mm.get("context", "GLOBAL").upper() == old_upper:
                mm["context"] = new_upper

        # --- Persist to disk ---
        # Determine file based on context type
        for path in ["config/system_config.json", "config/website_contexts.json"]:
            if not os.path.exists(path):
                continue
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                for c in data.get("contexts", []):
                    if c.get("id") == old_id:
                        c["id"] = new_id
                        c["name"] = new_id
                with open(path, "w") as f:
                    json.dump(data, f, indent=4)
            except Exception as e:
                print(f"ActionRegistry: rename_context disk write error: {e}")

        # Static mappings
        try:
            all_mappings = [{"gesture_id": g, "context": ctx, "action_id": a}
                            for (g, ctx), a in self.static_mappings.items()]
            with open(self.gestures_path, "w") as f:
                json.dump(all_mappings, f, indent=4)
        except Exception as e:
            print(f"ActionRegistry: rename_context static persist error: {e}")

        # Chain mappings
        try:
            with open("config/gesture_chains.json", "w") as f:
                json.dump({"chains": self.chain_mappings}, f, indent=4)
        except Exception as e:
            print(f"ActionRegistry: rename_context chain persist error: {e}")

        # Motion mappings
        try:
            all_actions = [{"id": a.id, "name": a.name, "type": a.type, "payload": a.payload}
                           for a in self.actions.values()]
            with open(self.actions_path, "w") as f:
                json.dump({"actions": all_actions, "motion_mappings": self.motion_mappings}, f, indent=4)
        except Exception as e:
            print(f"ActionRegistry: rename_context motion persist error: {e}")

        self.config_changed.emit({"type": "context"})
        print(f"[REGISTRY] Context renamed: '{old_id}' -> '{new_id}'")
        return True

    def delete_context_by_name(self, context_id: str) -> None:
        """Delete context + cascade remove ALL mappings referencing it. Full replacement for existing delete_context."""
        old_upper = context_id.upper()

        # Remove from in-memory contexts list
        self.contexts = [c for c in self.contexts if c.get("id") != context_id]

        # Cascade: static_mappings
        self.static_mappings = {
            k: v for k, v in self.static_mappings.items()
            if k[1] != old_upper
        }

        # Cascade: chain_mappings
        self.chain_mappings = [
            cm for cm in self.chain_mappings
            if cm.get("context", "GLOBAL").upper() != old_upper
        ]

        # Cascade: motion_mappings
        self.motion_mappings = [
            mm for mm in self.motion_mappings
            if mm.get("context", "GLOBAL").upper() != old_upper
        ]

        # Remove any website capture with matching window_title
        self.website_captures = [
            cap for cap in self.website_captures
            if cap.get("window_title", "").split(" - ")[0].strip() != context_id
        ]

        # Persist changes
        for path in ["config/system_config.json", "config/website_contexts.json"]:
            if not os.path.exists(path):
                continue
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                data["contexts"] = [c for c in data.get("contexts", []) if c.get("id") != context_id]
                with open(path, "w") as f:
                    json.dump(data, f, indent=4)
            except Exception as e:
                print(f"ActionRegistry: delete_context_by_name disk error: {e}")

        try:
            all_mappings = [{"gesture_id": g, "context": ctx, "action_id": a}
                            for (g, ctx), a in self.static_mappings.items()]
            with open(self.gestures_path, "w") as f:
                json.dump(all_mappings, f, indent=4)
        except Exception: pass

        try:
            with open("config/gesture_chains.json", "w") as f:
                json.dump({"chains": self.chain_mappings}, f, indent=4)
        except Exception: pass

        try:
            all_actions = [{"id": a.id, "name": a.name, "type": a.type, "payload": a.payload}
                           for a in self.actions.values()]
            with open(self.actions_path, "w") as f:
                json.dump({"actions": all_actions, "motion_mappings": self.motion_mappings}, f, indent=4)
        except Exception: pass

        try:
            with open("config/website_captures.json", "w") as f:
                json.dump({"captures": self.website_captures}, f, indent=4)
        except Exception: pass

        self.config_changed.emit({"type": "context"})
        print(f"[REGISTRY] Context deleted: '{context_id}' + all cascaded mappings removed.")

    def rename_website_capture(self, old_title: str, new_title: str) -> bool:
        """Rename the display label of a website capture entry."""
        new_title = new_title.strip()
        if not new_title:
            return False
        found = False
        for cap in self.website_captures:
            if cap.get("window_title") == old_title:
                cap["window_title"] = new_title
                found = True
                break
        if not found:
            return False
        try:
            with open("config/website_captures.json", "w") as f:
                json.dump({"captures": self.website_captures}, f, indent=4)
        except Exception: pass
        self.config_changed.emit({"type": "capture"})
        return True

    def delete_website_capture(self, window_title: str) -> None:
        """Remove a website capture entry (does NOT delete the associated context)."""
        self.website_captures = [
            cap for cap in self.website_captures
            if cap.get("window_title") != window_title
        ]
        try:
            with open("config/website_captures.json", "w") as f:
                json.dump({"captures": self.website_captures}, f, indent=4)
        except Exception: pass
        self.config_changed.emit({"type": "capture"})

