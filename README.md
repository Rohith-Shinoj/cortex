# Cortex Codeflow

[![PyPI](https://img.shields.io/pypi/v/cortex-codeflow?color=blue&label=PyPI)](https://pypi.org/project/cortex-codeflow/)
[![npm](https://img.shields.io/npm/v/cortex-codeflow?color=red&label=npm)](https://www.npmjs.com/package/cortex-codeflow)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-15%20passed-brightgreen)](#tests)

**AST-driven codeflow analysis engine for LLM agents.**

Cortex parses Python repositories using [Tree-Sitter](https://tree-sitter.github.io/tree-sitter/) to construct:

- **Cross-file call graphs** — which files/functions call which
- **Symbol topology** — exported classes, functions, and their signatures
- **Import dependency edges** — module-level dependency resolution
- **Control-flow complexity metrics** — branch counts per file
- **Persistent structural map** (`.cortex/map.jsonl`) — token-dense LLM context with ~90% token reduction vs. raw file ingestion

The goal: let an LLM agent navigate an entire repository's execution logic **without brute-force context-window ingestion** of every file.

---

## Install

```bash
# Python (PyPI)
pip install cortex-codeflow

# Node.js (npm) — wraps the Python engine
npm install -g cortex-codeflow
# or one-shot:
npx cortex-codeflow trace .
```

---

## Quick Start

```bash
# Initialize in your repo
cortex init

# Full sync → generates .cortex/map.jsonl + .cortex/callgraph.json
cortex sync

# Build and display the cross-file call graph
cortex trace .
```

**Output of `cortex trace .`:**

```
🔍 Building AST codeflow graph for: /my/project

● src/main.py
  exports : main, setup_logging
  calls   → src/server.py src/config.py

○ src/server.py
  exports : Server, handle_request
  calls   → src/db.py src/auth.py
  called← : src/main.py

○ src/db.py
  exports : Database, query
  called← : src/server.py

────────────────────────────────────────────────
  4 files · 6 call edges resolved
```

---

## CLI Commands

| Command | Description |
|---|---|
| `cortex init` | Initialise `.cortex/` in current directory, inject editor rules, install git hooks |
| `cortex sync` | Full repo parse → `map.jsonl` + `callgraph.json` |
| `cortex trace [path]` | Build and display call graph |
| `cortex trace . --json` | Output raw JSON (pipe to `jq`, save to file, etc.) |
| `cortex trace . --file src/app.py` | Show graph for a single file |
| `cortex trace . --depth 2` | Expand to 2-hop reachability |
| `cortex watch` | Start reactive daemon — auto-updates map on file save |
| `cortex watch --daemon` | Run daemon in background |
| `cortex prompt` | Copy optimised LLM system prompt to clipboard |

---

## Python API

```python
from cortex import CortexParser, CortexMapper, CallGraphBuilder

# Parse a single file
parser = CortexParser()
result = parser.parse_file("mymodule.py", open("mymodule.py").read())
# result = {
#   "f": "mymodule.py",
#   "d": "Module docstring",
#   "c": {"MyClass": {"m": ["__init__(self)", "process(self, x: int) -> str"]}},
#   "fn": ["top_level_func(x: int) -> bool"],
#   "imports": [{"type": "from", "module": "os.path", "names": ["join"]}],
#   "calls": ["os.path.join", "MyClass", "subprocess.run"],
#   "cf": {"if": 3, "for": 1, "try": 2}
# }

# Full repo analysis
mapper = CortexMapper("/path/to/repo")
mapper.full_sync()

# Cross-file call graph
graph = mapper.build_call_graph()
# graph = {
#   "src/app.py":    {"symbols": ["App"], "calls": ["src/db.py"], "called_by": []},
#   "src/db.py":     {"symbols": ["Database"], "calls": [], "called_by": ["src/app.py"]},
# }

# Or use the builder directly on your own map data
builder = CallGraphBuilder()
graph = builder.build(mapper.map_data)
```

---

## Node.js API

```js
const cortex = require('cortex-codeflow');

// Get the call graph as a JS object
const graph = await cortex.trace('/path/to/repo');
console.log(graph['src/app.py'].calls); // ['src/db.py', 'src/auth.py']

// Perform a sync and get the map entries
const map = await cortex.sync('/path/to/repo');
map.forEach(entry => console.log(entry.f, Object.keys(entry.c || {})));

// Load a previously computed graph from disk (no re-parse)
const cached = cortex.loadGraph('/path/to/repo');
```

---

## Architecture

```
.cortex/
├── map.jsonl        ← Structural map: one JSON object per file
│                      Classes, functions, imports, calls, control-flow
├── callgraph.json   ← Cross-file call graph with forward + reverse edges
├── brain.yaml       ← Persistent agent state: objective, rules, active surface
└── daemon.pid       ← Background daemon PID

src/cortex/
├── parser.py        ← CortexParser + CallGraphBuilder (Tree-Sitter core)
├── mapper.py        ← CortexMapper: incremental hashing + graph persistence
├── brain.py         ← CortexBrain: git-aware agent state
├── daemon.py        ← watchdog-powered reactive daemon
├── cli.py           ← Click CLI (init, sync, trace, watch, prompt)
└── utils.py         ← .gitignore-aware repo walker
```

**How the call graph is built:**

1. **Parse** — Tree-Sitter walks each `.py` file, extracting call expressions, import statements, and exported symbols
2. **Symbol table** — maps `ClassName/function_name → defining file`
3. **Import resolution** — `from cortex.parser import X` → creates an edge to `src/cortex/parser.py`
4. **Call site matching** — `CortexParser()` at a call site → matched to the file that exports `CortexParser`
5. **Reverse edges** — `called_by` populated by inverting all forward edges

---

## Why Cortex?

| Problem | Without Cortex | With Cortex |
|---|---|---|
| **Agent understanding a large repo** | 50+ `read_file` calls, 100k+ tokens | 1 `read_file` on `map.jsonl`, ~3k tokens |
| **Finding where a function is defined** | Grep across all files | Instant lookup in `callgraph.json` |
| **Impact analysis of a change** | Manual + guesswork | `called_by` edges show all callers |
| **Agent drift across sessions** | Context reset = starting over | `brain.yaml` persists objective + state |

---

## Tests

```bash
git clone https://github.com/Rohith-Shinoj/cortex
cd cortex
pip install -e ".[dev]"
pytest tests/ -v
```

```
15 passed in 0.06s
```

---

## Use with AI Editors

After `cortex init`, your `.cursorrules` / `.windsurfrules` are updated with the mandatory protocol. In Cursor/Windsurf/Claude Code:

```
User: /cortex why is the auth middleware rejecting valid tokens?
```

The agent reads `.cortex/map.jsonl` and `.cortex/callgraph.json` first, identifies the exact file, then requests only that file — not the entire repo.

---

## Contributing

PRs welcome. Roadmap:
- [ ] JavaScript/TypeScript support (Tree-Sitter-JavaScript grammar)
- [ ] Rust support
- [ ] MCP server mode (serve map + graph over Model Context Protocol)
- [ ] VS Code extension

---

## License

MIT © Rohith Shinoj
