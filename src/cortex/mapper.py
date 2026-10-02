"""
cortex.mapper
~~~~~~~~~~~~~
Repository mapper: walks files, calls the parser, builds call graphs,
and persists the structural map as map.jsonl.
"""
import os
import json
import hashlib
from typing import Dict, Any, Optional

from cortex.parser import CortexParser, CallGraphBuilder
from cortex.utils import walk_repo


class CortexMapper:
    """
    Incremental, hash-gated mapper that converts a Python repository into
    a compact structural map (map.jsonl) and a cross-file call graph.
    """

    def __init__(self, root_dir: str):
        self.root_dir = root_dir
        self.cortex_dir = os.path.join(root_dir, ".cortex")
        self.map_path = os.path.join(self.cortex_dir, "map.jsonl")
        self.graph_path = os.path.join(self.cortex_dir, "callgraph.json")
        self.parser = CortexParser()
        self.graph_builder = CallGraphBuilder()
        self.file_hashes: Dict[str, str] = {}   # rel_path -> md5
        self.map_data: Dict[str, Any] = {}       # rel_path -> parse result

    # ------------------------------------------------------------------
    # Full sync
    # ------------------------------------------------------------------

    def full_sync(self):
        """Walk the entire repo, parse all .py files, save map + call graph."""
        os.makedirs(self.cortex_dir, exist_ok=True)

        self.map_data = {}
        self.file_hashes = {}

        for file_path in walk_repo(self.root_dir):
            self._parse_file(file_path)

        self.save_map()
        self.save_call_graph()

    # ------------------------------------------------------------------
    # Incremental update (called by daemon)
    # ------------------------------------------------------------------

    def update_file(self, file_path: str):
        """Re-parse a single file if its content has changed."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception:
            return

        rel_path = os.path.relpath(file_path, self.root_dir)
        content_hash = hashlib.md5(content.encode("utf-8")).hexdigest()

        if self.file_hashes.get(rel_path) == content_hash:
            return  # unchanged

        parsed = self.parser.parse_file(rel_path, content)
        self.map_data[rel_path] = parsed
        self.file_hashes[rel_path] = content_hash

    def remove_file(self, file_path: str):
        """Remove a deleted file from the in-memory map."""
        rel_path = os.path.relpath(file_path, self.root_dir)
        self.map_data.pop(rel_path, None)
        self.file_hashes.pop(rel_path, None)

    # ------------------------------------------------------------------
    # Call Graph
    # ------------------------------------------------------------------

    def build_call_graph(self) -> Dict[str, Any]:
        """
        Build and return the cross-file call graph from current map_data.

        Returns:
            { rel_path: {"symbols": [...], "calls": [...], "called_by": [...]} }
        """
        return self.graph_builder.build(self.map_data)

    def save_call_graph(self):
        """Persist the call graph to .cortex/callgraph.json."""
        os.makedirs(self.cortex_dir, exist_ok=True)
        graph = self.build_call_graph()
        with open(self.graph_path, "w", encoding="utf-8") as f:
            json.dump(graph, f, indent=2)

    def load_call_graph(self) -> Optional[Dict[str, Any]]:
        """Load an existing call graph from disk, or None if not found."""
        if not os.path.exists(self.graph_path):
            return None
        with open(self.graph_path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save_map(self):
        """Persist map_data as .cortex/map.jsonl."""
        os.makedirs(self.cortex_dir, exist_ok=True)
        with open(self.map_path, "w", encoding="utf-8") as f:
            protocol_guard = {
                "_protocol": (
                    "FORBIDDEN: Do not use discovery tools. "
                    "Use this map to locate logic."
                )
            }
            f.write(json.dumps(protocol_guard) + "\n")
            for rel_path in sorted(self.map_data.keys()):
                f.write(json.dumps(self.map_data[rel_path]) + "\n")

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _parse_file(self, file_path: str):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception:
            return

        rel_path = os.path.relpath(file_path, self.root_dir)
        content_hash = hashlib.md5(content.encode("utf-8")).hexdigest()

        parsed = self.parser.parse_file(rel_path, content)
        self.map_data[rel_path] = parsed
        self.file_hashes[rel_path] = content_hash
