import time
import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from cortex.mapper import CortexMapper
from cortex.brain import CortexBrain
from cortex.utils import get_ignored_spec, is_ignored

class CortexHandler(FileSystemEventHandler):
    def __init__(self, mapper: CortexMapper, brain: CortexBrain, root_dir: str):
        self.mapper = mapper
        self.brain = brain
        self.root_dir = root_dir
        self.spec = get_ignored_spec(root_dir)
        self.debounce_timer = {} # path -> last_trigger_time

    def on_modified(self, event):
        if event.is_directory:
            return
        self._handle_change(event.src_path)

    def on_created(self, event):
        if event.is_directory:
            return
        self._handle_change(event.src_path)

    def on_deleted(self, event):
        if event.is_directory:
            return
        self._handle_deletion(event.src_path)

    def on_moved(self, event):
        self._handle_deletion(event.src_path)
        self._handle_change(event.dest_path)

    def _handle_change(self, path):
        if self._should_ignore(path):
            return
        
        # Debounce: only process if 500ms has passed since last save
        now = time.time()
        
        # Struggle/Hot Zone Detection
        # If modified more than 3 times in 60 seconds, mark as Hot
        if not hasattr(self, 'change_history'):
            self.change_history = {} # path -> [timestamps]
        
        if path not in self.change_history:
            self.change_history[path] = []
        
        self.change_history[path].append(now)
        # Keep only last 60s
        self.change_history[path] = [t for t in self.change_history[path] if now - t < 60]
        
        if len(self.change_history[path]) >= 3:
            # Add a temporary 'trap' or warning to the brain
            rel_path = os.path.relpath(path, self.root_dir)
            self.brain.add_trap(f"High-frequency edits on {rel_path}. Possible logic struggle detected.")

        if path in self.debounce_timer and (now - self.debounce_timer[path]) < 0.5:
            return
        self.debounce_timer[path] = now

        if path.endswith('.py'):
            self.mapper.update_file(path)
            self.mapper.save_map()
        
        self.brain.update_active_surface(path)

    def _handle_deletion(self, path):
        if self._should_ignore(path):
            return
        
        if path.endswith('.py'):
            self.mapper.remove_file(path)
            self.mapper.save_map()

    def _should_ignore(self, path):
        if is_ignored(path, self.spec, self.root_dir):
            return True
        if '.cortex' in path or '.git' in path:
            return True
        return False

def start_daemon(root_dir: str):
    mapper = CortexMapper(root_dir)
    brain = CortexBrain(root_dir)
    brain.load()
    
    # Initial sync
    mapper.full_sync()
    
    event_handler = CortexHandler(mapper, brain, root_dir)
    observer = Observer()
    observer.schedule(event_handler, root_dir, recursive=True)
    observer.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
