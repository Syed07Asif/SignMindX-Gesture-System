import json
import os

class ChainRegistry:
    def __init__(self, config_path="config/gesture_chains.json"):
        self._chains_path = config_path
        self._chains = []
        self._load_chains()

    def _load_chains(self):
        import json
        import os

        if not os.path.exists(self._chains_path):
            self._chains = []
            return

        with open(self._chains_path, "r") as f:
            data = json.load(f)

        # Support both formats:
        # 1) { "chains": [...] }
        # 2) [ ... ]
        raw_list = data["chains"] if isinstance(data, dict) and "chains" in data else data
        if not isinstance(raw_list, list):
            raw_list = []
            
        # Filter duplicates by sequence + context (keeping last occurrence)
        unique_chains = {}
        for c in raw_list:
            seq = tuple(c.get("sequence", []))
            ctx = c.get("context", "GLOBAL").upper()
            unique_chains[(seq, ctx)] = c
            
        self._chains = list(unique_chains.values())

    def get_action_id_for_chain(self, chain_sequence: list) -> str | None:
        """
        chain_sequence is list like ["fist","open_palm"]
        """
        for chain in self._chains:
            if chain.get("sequence") == chain_sequence:
                return chain.get("action_id")
        return None

    def get_all_chains(self) -> list:
        return self._chains

    def delete_chain_by_sequence_and_context(self, sequence: list, context: str) -> bool:
        """Central source-of-truth chain deletion. Emits config_changed by mutating original JSON list."""
        if not os.path.exists(self._chains_path):
            return False
            
        try:
            with open(self._chains_path, "r") as f:
                data = json.load(f)
            
            raw_list = data["chains"] if isinstance(data, dict) and "chains" in data else data
            if not isinstance(raw_list, list):
                return False
                
            initial_count = len(raw_list)
            
            # Remove matching chains
            filtered_list = [
                c for c in raw_list 
                if not (c.get("sequence") == sequence and c.get("context", "GLOBAL").upper() == context.upper())
            ]
            
            if len(filtered_list) == initial_count:
                return False
                
            # Write back maintaining structure
            if isinstance(data, dict) and "chains" in data:
                data["chains"] = filtered_list
            else:
                data = filtered_list
                
            with open(self._chains_path, "w") as f:
                json.dump(data, f, indent=4)
                
            self._load_chains() # Resync memory
            return True
        except Exception as e:
            print(f"ChainRegistry: Error deleting chain: {e}")
            return False

    def reload(self):
        self._load_chains()
