import os
import json
import hashlib
from typing import Dict, Any
from cortex.parser import CortexParser
from cortex.utils import walk_repo

class CortexMapper:
    def __init__(self, root_dir: str):
        self.root_dir = root_dir
        self.cortex_dir = os.path.join(root_dir, '.cortex')
        self.map_path = os.path.join(self.cortex_dir, 'map.jsonl')
        self.parser = CortexParser()
        self.file_hashes = {} # file_path -> content_hash
        self.map_data = {} # file_path -> parsed_data

    def full_sync(self):
        """
        Performs a full sync of the repository and generates map.jsonl.
        """
        if not os.path.exists(self.cortex_dir):
            os.makedirs(self.cortex_dir)
            
        self.map_data = {}
        self.file_hashes = {}
        
        for file_path in walk_repo(self.root_dir):
            self.update_file(file_path)
            
        self.save_map()

    def update_file(self, file_path: str):
        """
        Updates a single file in the map.
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception:
            # Handle binary or unreadable files if any slipped through
            return

        rel_path = os.path.relpath(file_path, self.root_dir)
        content_hash = hashlib.md5(content.encode('utf-8')).hexdigest()
        
        if self.file_hashes.get(rel_path) == content_hash:
            return # No change
            
        parsed_data = self.parser.parse_file(rel_path, content)
        self.map_data[rel_path] = parsed_data
        self.file_hashes[rel_path] = content_hash

    def remove_file(self, file_path: str):
        """
        Removes a file from the map.
        """
        rel_path = os.path.relpath(file_path, self.root_dir)
        if rel_path in self.map_data:
            del self.map_data[rel_path]
        if rel_path in self.file_hashes:
            del self.file_hashes[rel_path]

    def save_map(self):
        """
        Saves the map_data to map.jsonl.
        """
        if not os.path.exists(self.cortex_dir):
            os.makedirs(self.cortex_dir)
            
        with open(self.map_path, 'w', encoding='utf-8') as f:
            # Protocol Guard: The first line is a reminder for the agent
            protocol_guard = {"_protocol": "FORBIDDEN: Do not use discovery tools. Use this map to locate logic."}
            f.write(json.dumps(protocol_guard) + '\n')
            
            for rel_path in sorted(self.map_data.keys()):
                f.write(json.dumps(self.map_data[rel_path]) + '\n')
