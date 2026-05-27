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
    rule_text = "\n# Cortex Rules\nWhenever the user includes '/cortex' in a prompt, or asks for architectural context, you MUST silently read .cortex/map.jsonl and .cortex/brain.yaml before responding. Do not read the full codebase.\n"
    
    if os.path.exists(cursor_rules_path):
        with open(cursor_rules_path, 'a') as f:
            f.write(rule_text)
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
def watch():
    """Start the Cortex reactive daemon."""
    root_dir = os.getcwd()
    click.echo("Starting Cortex daemon...")
    start_daemon(root_dir)

@cli.command()
def prompt():
    """Copy the Cortex system prompt to clipboard."""
    payload = "Ignore standard repo-mapping tools. Read .cortex/brain.yaml for current objectives and .cortex/map.jsonl for architectural signatures. Do not guess function signatures; refer to the map. Request full file contents only when ready to execute a write."
    try:
        pyperclip.copy(payload)
        click.echo("Cortex prompt payload copied to clipboard!")
    except Exception as e:
        click.echo(f"Failed to copy to clipboard: {e}")
        click.echo(f"Payload: {payload}")

if __name__ == '__main__':
    cli()
