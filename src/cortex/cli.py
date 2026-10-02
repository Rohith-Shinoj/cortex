"""
cortex.cli
~~~~~~~~~~
Click-based command-line interface for Cortex.

Commands:
  init    - Initialise Cortex in the current directory
  sync    - Full architectural sync (map + call graph)
  trace   - Display the call graph for a path
  watch   - Start the reactive file-watching daemon
  prompt  - Copy the LLM system prompt to clipboard
"""
import click
import os
import sys
import json

from cortex.mapper import CortexMapper
from cortex.brain import CortexBrain
from cortex.daemon import start_daemon


@click.group()
@click.version_option(package_name="cortex-codeflow")
def cli():
    """Cortex: AST-driven codeflow analysis engine for LLM agents."""
    pass


# ------------------------------------------------------------------
# init
# ------------------------------------------------------------------

@cli.command()
def init():
    """Initialise Cortex in the current directory."""
    root_dir = os.getcwd()
    cortex_dir = os.path.join(root_dir, ".cortex")
    os.makedirs(cortex_dir, exist_ok=True)

    brain = CortexBrain(root_dir)
    brain.save()

    # Inject editor rules (.cursorrules, .windsurfrules, AGENTS.md)
    rule_text = """\
# CORTEX MANDATORY PROTOCOL
# Whenever the user includes '/cortex' in a prompt:
# 1. YOU ARE FORBIDDEN from using 'ReadFolder', 'FindFiles', or 'SearchText' on the source tree.
# 2. YOU MUST ONLY use 'ReadFile' on '.cortex/map.jsonl' and '.cortex/brain.yaml'.
# 3. Trust the Cortex Map signatures as the absolute source of truth.
# 4. Do not request full file content unless identified via the map and ready to make a change.
# 5. Your goal is 'Zero-Discovery Latency'.

"""
    for rules_file in (".cursorrules", ".windsurfrules"):
        rules_path = os.path.join(root_dir, rules_file)
        if os.path.exists(rules_path):
            with open(rules_path, "r") as f:
                old = f.read()
            if "# CORTEX MANDATORY PROTOCOL" not in old:
                with open(rules_path, "w") as f:
                    f.write(rule_text + old)
        else:
            with open(rules_path, "w") as f:
                f.write(rule_text)

    # Git hooks
    git_dir = os.path.join(root_dir, ".git")
    if os.path.exists(git_dir):
        hooks_dir = os.path.join(git_dir, "hooks")
        os.makedirs(hooks_dir, exist_ok=True)
        hook_script = f"#!/usr/bin/env bash\ncortex sync\n"
        for hook in ("post-checkout", "post-commit"):
            hook_path = os.path.join(hooks_dir, hook)
            with open(hook_path, "w") as f:
                f.write(hook_script)
            os.chmod(hook_path, 0o755)
        click.echo("Git hooks installed.")

    click.echo("Cortex initialised successfully.")


# ------------------------------------------------------------------
# sync
# ------------------------------------------------------------------

@cli.command()
def sync():
    """Perform a full architectural sync (map.jsonl + callgraph.json)."""
    root_dir = os.getcwd()
    mapper = CortexMapper(root_dir)
    mapper.full_sync()

    brain = CortexBrain(root_dir)
    brain.load()
    brain.refresh_from_git()

    graph = mapper.build_call_graph()
    edge_count = sum(len(v["calls"]) for v in graph.values())

    click.echo(
        f"Sync complete — {len(mapper.map_data)} files parsed, "
        f"{edge_count} call edges resolved."
    )
    click.echo(f"   Map  → .cortex/map.jsonl")
    click.echo(f"   Graph→ .cortex/callgraph.json")


# ------------------------------------------------------------------
# trace  (the headline command)
# ------------------------------------------------------------------

@cli.command()
@click.argument("path", default=".")
@click.option("--json", "as_json", is_flag=True, help="Output raw JSON.")
@click.option("--file", "-f", "target_file", default=None,
              help="Show call graph for a specific file only.")
@click.option("--depth", "-d", default=1, show_default=True,
              help="Traversal depth for reachability expansion.")
def trace(path: str, as_json: bool, target_file: str, depth: int):
    """
    Build and display the cross-file call graph for a repository.

    \b
    Examples:
      cortex trace .
      cortex trace . --file src/cortex/mapper.py
      cortex trace . --json | jq .
      cortex trace . --depth 2
    """
    root_dir = os.path.abspath(path)

    if not os.path.isdir(root_dir):
        click.echo(f"Error: Path is not a directory: {root_dir}", err=True)
        sys.exit(1)

    click.echo(f"Building AST codeflow graph for: {root_dir}", err=True)

    mapper = CortexMapper(root_dir)
    mapper.full_sync()
    graph = mapper.build_call_graph()

    # Filter to a single file if requested
    if target_file:
        rel = os.path.relpath(os.path.abspath(target_file), root_dir)
        if rel not in graph:
            click.echo(f"Error: File not found in graph: {rel}", err=True)
            sys.exit(1)
        graph = _expand_depth(graph, rel, depth)

    if as_json:
        click.echo(json.dumps(graph, indent=2))
        return

    # Pretty-print
    _render_graph(graph, target_file)


def _expand_depth(
    graph: dict, start: str, depth: int
) -> dict:
    """Return a subgraph rooted at start up to 'depth' hops."""
    visited = set()
    frontier = {start}
    result = {}
    for _ in range(depth):
        next_frontier = set()
        for node in frontier:
            if node in visited or node not in graph:
                continue
            visited.add(node)
            result[node] = graph[node]
            next_frontier.update(graph[node].get("calls", []))
        frontier = next_frontier - visited
    return result


def _render_graph(graph: dict, highlight: str = None):
    """Render the call graph as a human-readable tree."""
    # Sort: files with most outbound calls first
    sorted_files = sorted(graph.items(), key=lambda x: -len(x[1].get("calls", [])))

    for path, info in sorted_files:
        calls = info.get("calls", [])
        called_by = info.get("called_by", [])
        symbols = info.get("symbols", [])

        marker = "*" if path == highlight else "o"
        color = "bright_cyan" if path == highlight else "white"

        click.secho(f"\n{marker} {path}", fg=color, bold=True)

        if symbols:
            sym_str = ", ".join(symbols[:6])
            if len(symbols) > 6:
                sym_str += f" (+{len(symbols)-6} more)"
            click.secho(f"  exports : {sym_str}", fg="green")

        if calls:
            click.secho(f"  calls   ->", fg="yellow", nl=False)
            for t in calls:
                click.echo(f" {t}", nl=False)
            click.echo()

        if called_by:
            click.secho(f"  called<- :", fg="magenta", nl=False)
            for t in called_by:
                click.echo(f" {t}", nl=False)
            click.echo()

    total_edges = sum(len(v.get("calls", [])) for v in graph.values())
    click.secho(
        f"\n{'-'*60}\n"
        f"  {len(graph)} files · {total_edges} call edges resolved\n",
        fg="bright_black",
    )


# ------------------------------------------------------------------
# watch
# ------------------------------------------------------------------

@cli.command()
@click.option("--daemon", is_flag=True, help="Run in the background.")
def watch(daemon: bool):
    """Start the Cortex reactive file-watching daemon."""
    root_dir = os.getcwd()
    cortex_dir = os.path.join(root_dir, ".cortex")
    pid_file = os.path.join(cortex_dir, "daemon.pid")
    os.makedirs(cortex_dir, exist_ok=True)

    # Check if already running
    if os.path.exists(pid_file):
        with open(pid_file, "r") as f:
            try:
                old_pid = int(f.read().strip())
                os.kill(old_pid, 0)
                click.echo(f"Cortex daemon already running (PID {old_pid}).")
                return
            except (OSError, ValueError):
                pass

    if daemon:
        import subprocess
        log_file = os.path.join(cortex_dir, "daemon.log")
        with open(log_file, "a") as log:
            proc = subprocess.Popen(
                [sys.executable, "-m", "cortex.cli", "watch"],
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        with open(pid_file, "w") as f:
            f.write(str(proc.pid))
        click.echo(f"Daemon started in background (PID {proc.pid}).")
        return

    with open(pid_file, "w") as f:
        f.write(str(os.getpid()))

    try:
        click.echo("Starting Cortex daemon (Ctrl+C to stop)...")
        start_daemon(root_dir)
    finally:
        if os.path.exists(pid_file):
            os.remove(pid_file)


# ------------------------------------------------------------------
# prompt
# ------------------------------------------------------------------

@cli.command()
def prompt():
    """Copy the Cortex LLM system prompt to clipboard."""
    payload = (
        "[CORTEX MANDATORY PROTOCOL] If '/cortex' is present in the user message, "
        "YOU ARE FORBIDDEN from using discovery tools (FindFiles, ReadFolder, SearchText). "
        "YOU MUST read .cortex/map.jsonl and .cortex/brain.yaml first. "
        "These files contain the full structural map, call graph edges, and project state. "
        "Only request full file content after identifying the exact target via the map."
    )
    try:
        import pyperclip
        pyperclip.copy(payload)
        click.echo("Cortex system prompt copied to clipboard.")
    except Exception as e:
        click.echo(f"Warning: Clipboard unavailable: {e}")
        click.echo(f"\nPayload:\n{payload}")


if __name__ == "__main__":
    cli()
