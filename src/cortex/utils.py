import os
import pathspec

def get_ignored_spec(root_dir):
    """
    Parses the .gitignore file in the root directory and returns a pathspec.PathSpec object.
    """
    gitignore_path = os.path.join(root_dir, '.gitignore')
    if not os.path.exists(gitignore_path):
        return pathspec.PathSpec.from_lines('gitwildmatch', [])
    
    with open(gitignore_path, 'r') as f:
        spec = pathspec.PathSpec.from_lines('gitwildmatch', f.readlines())
    return spec

def is_ignored(path, spec, root_dir):
    """
    Checks if a given path is ignored by the pathspec.
    """
    relative_path = os.path.relpath(path, root_dir)
    # pathspec expects the path to be relative to the root
    return spec.match_file(relative_path)

def walk_repo(root_dir):
    """
    Walks the repository and yields files that are not ignored by .gitignore.
    Also skips .git and .cortex directories.
    """
    spec = get_ignored_spec(root_dir)
    for root, dirs, files in os.walk(root_dir):
        # Filter out ignored directories
        dirs[:] = [d for d in dirs if not is_ignored(os.path.join(root, d), spec, root_dir) 
                  and d not in ('.git', '.cortex', 'lib', 'venv')]
        
        for file in files:
            file_path = os.path.join(root, file)
            if not is_ignored(file_path, spec, root_dir):
                # We only care about Python files for the MVP
                if file.endswith('.py'):
                    yield file_path
