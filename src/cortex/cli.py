import click
import os
import sys
import pyperclip
from cortex.mapper import CortexMapper
from cortex.brain import CortexBrain
from cortex.daemon import start_daemon

@click.group()
def cli():
    """Cortex: A Lightweight Project Soul for AI Agents."""
    pass

@cli.command()
def init():
    """Initialize Cortex in the current directory."""
    root_dir = os.getcwd()
    cortex_dir = os.path.join(root_dir, '.cortex')
    if not os.path.exists(cortex_dir):
        os.makedirs(cortex_dir)
    
    brain = CortexBrain(root_dir)
    brain.save()
    
    # Inject editor rules (MVP: .cursorrules)
    cursor_rules_path = os.path.join(root_dir, '.cursorrules')
    rule_text = """# CORTEX MANDATORY PROTOCOL
# Whenever the user includes '/cortex' in a prompt:
# 1. YOU ARE FORBIDDEN from using 'ReadFolder', 'FindFiles', or 'SearchText' on the source tree.
# 2. YOU MUST ONLY use 'ReadFile' on '.cortex/map.jsonl' and '.cortex/brain.yaml' to understand architecture and state.
# 3. Trust the Cortex Map signatures as the absolute source of truth.
# 4. Do not request the full content of a file unless you have identified it via the map and are ready to execute a specific code change.
# 5. Your goal is 'Zero-Discovery Latency'.

"""
    
    if os.path.exists(cursor_rules_path):
        with open(cursor_rules_path, 'r') as f:
            old_content = f.read()
        if "# CORTEX MANDATORY PROTOCOL" not in old_content:
            with open(cursor_rules_path, 'w') as f:
                f.write(rule_text + old_content)
    else:
        with open(cursor_rules_path, 'w') as f:
            f.write(rule_text)
            
    # Inject git hooks
    git_dir = os.path.join(root_dir, '.git')
    if os.path.exists(git_dir):
        hooks_dir = os.path.join(git_dir, 'hooks')
        if not os.path.exists(hooks_dir):
            os.makedirs(hooks_dir)
        
        cortex_bin = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'bin', 'cortex'))
        
        post_checkout = os.path.join(hooks_dir, 'post-checkout')
        post_commit = os.path.join(hooks_dir, 'post-commit')
        
        hook_script = f"#!/usr/bin/env bash\n{cortex_bin} sync\n"
        
        for hook in [post_checkout, post_commit]:
            with open(hook, 'w') as f:
                f.write(hook_script)
            os.chmod(hook, 0o755)
        click.echo("Git hooks installed.")

    click.echo("Cortex initialized successfully.")

@cli.command()
def sync():
    """Perform a full architectural sync."""
    root_dir = os.getcwd()
    mapper = CortexMapper(root_dir)
    mapper.full_sync()
    
    brain = CortexBrain(root_dir)
    brain.load()
    brain.refresh_from_git()
    
    click.echo(f"Full sync complete. Map saved to .cortex/map.jsonl")

@cli.command()
@click.option('--daemon', is_flag=True, help="Run in the background.")
def watch(daemon):
    """Start the Cortex reactive daemon."""
    root_dir = os.getcwd()
    cortex_dir = os.path.join(root_dir, '.cortex')
    pid_file = os.path.join(cortex_dir, 'daemon.pid')

    # Check if already running
    if os.path.exists(pid_file):
        with open(pid_file, 'r') as f:
            try:
                old_pid = int(f.read().strip())
                os.kill(old_pid, 0) # Check if process exists
                click.echo(f"Cortex daemon is already running (PID: {old_pid}).")
                return
            except (OSError, ValueError):
                pass # Process doesn't exist, proceed

    if daemon:
        # Simple backgrounding
        import subprocess
        log_file = os.path.join(cortex_dir, 'daemon.log')
        with open(log_file, 'a') as log:
            # We call ourselves without the --daemon flag
            cortex_bin = sys.argv[0]
            proc = subprocess.Popen(
                [sys.executable, cortex_bin, "watch"],
                stdout=log,
                stderr=log,
                start_new_session=True
            )
            with open(pid_file, 'w') as f:
                f.write(str(proc.pid))
            click.echo(f"Cortex daemon started in background (PID: {proc.pid}).")
            return

    # If not daemonized, run in foreground and track PID
    with open(pid_file, 'w') as f:
        f.write(str(os.getpid()))
    
    try:
        click.echo("Starting Cortex daemon...")
        start_daemon(root_dir)
    finally:
        if os.path.exists(pid_file):
            os.remove(pid_file)

@cli.command()
def prompt():
    """Copy the Cortex system prompt to clipboard."""
    payload = """[MANDATORY PROTOCOL] If '/cortex' is present, YOU ARE FORBIDDEN from using standard discovery tools (FindFiles, ReadFolder). YOU MUST read .cortex/map.jsonl and .cortex/brain.yaml first. They contain the full architectural signatures and project state. Request full implementation only after identifying the target file in the map."""
    try:
        pyperclip.copy(payload)
        click.echo("Cortex hyper-optimized payload copied to clipboard!")
    except Exception as e:
        click.echo(f"Failed to copy to clipboard: {e}")
        click.echo(f"Payload: {payload}")

if __name__ == '__main__':
    cli()
