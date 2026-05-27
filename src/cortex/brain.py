import os
import yaml
import time
from typing import List, Dict, Any

class CortexBrain:
    def __init__(self, root_dir: str):
        self.root_dir = root_dir
        self.cortex_dir = os.path.join(root_dir, '.cortex')
        self.brain_path = os.path.join(self.cortex_dir, 'brain.yaml')
        self.data = {
            "objective": "No active objective",
            "rules": [],
            "traps": [],
            "active_surface": []
        }

    def load(self):
        if os.path.exists(self.brain_path):
            with open(self.brain_path, 'r') as f:
                self.data = yaml.safe_load(f) or self.data

    def save(self):
        if not os.path.exists(self.cortex_dir):
            os.makedirs(self.cortex_dir)
        
        # Minified YAML: represent data in a compact way
        with open(self.brain_path, 'w') as f:
            yaml.dump(self.data, f, default_flow_style=False, sort_keys=False)

    def update_active_surface(self, file_path: str):
        rel_path = os.path.relpath(file_path, self.root_dir)
        current_time = self._format_time(time.time())
        
        # Remove if already exists to move to top
        self.data["active_surface"] = [item for item in self.data["active_surface"] if item.get("f") != rel_path]
        
        # Add to front (most recent)
        self.data["active_surface"].insert(0, {"f": rel_path, "t": current_time})
        
        # Keep only top 10
        self.data["active_surface"] = self.data["active_surface"][:10]
        self.save()

    def refresh_from_git(self):
        """
        Infers intent and history from Git.
        """
        try:
            import subprocess
            # 1. Infer Objective from Branch
            branch = subprocess.check_output(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], stderr=subprocess.DEVNULL).decode('utf8').strip()
            if branch and branch not in ('master', 'main', 'HEAD'):
                objective = branch.split('/')[-1].replace('-', ' ').replace('_', ' ')
                self.data["objective"] = f"Working on {objective}"
            
            # 2. Track History from last 5 commits
            commits = subprocess.check_output(['git', 'log', '-5', '--pretty=format:%s'], stderr=subprocess.DEVNULL).decode('utf8').split('\n')
            self.data["recent_history"] = []
            for msg in commits:
                status = "Completed" if any(x in msg.lower() for x in ['fix', 'feat', 'done', 'complete']) else "Attempt"
                self.data["recent_history"].append({"msg": msg, "status": status})
                
            self.save()
        except Exception:
            pass

    def set_objective(self, objective: str):
        self.data["objective"] = objective
        self.save()

    def add_rule(self, rule: str):
        if rule not in self.data["rules"]:
            self.data["rules"].append(rule)
            self.save()

    def add_trap(self, trap: str):
        if trap not in self.data["traps"]:
            self.data["traps"].append(trap)
            self.save()
