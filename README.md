# 🧠 Cortex: The Lightweight Project Soul for AI Agents

Cortex is a zero-friction, hyper-optimized context engine designed for the era of Agentic AI. It solves the **"Context Tax"** and **"Agent Amnesia"** by providing a token-dense map of your codebase and a persistent memory of your objectives.

## 🚀 One-Command Install (The Caveman Approach)

Paste this into your terminal to activate Cortex in your current repository:

```bash
curl -fsSL https://raw.githubusercontent.com/Rohith-Shinoj/cortex/main/install.sh | bash
```

## ✨ Why Cortex?

1.  **90% Token Reduction:** Instead of the agent reading every line of code, it reads a single, AST-parsed `map.jsonl` containing only structural signatures.
2.  **Zero Latency:** Eliminates the "Latency Tax" of agents executing dozens of sequential `read_file` calls.
3.  **Telepathic Sync:** Automatically infers your current goal from Git branches and tracks your `active_surface` (recently touched files).
4.  **Editor Native:** Injects rules into `.cursorrules` or `.windsurfrules` so the agent knows to use the "Soul" automatically.

## 🛠 Usage

Once installed, just use the **`/cortex`** trigger in your AI Editor (Cursor, Windsurf, Claude Code):

> "User: /cortex why is the database connection leaking?"

Cortex ensures the agent reads the map and brain first, identifies the exact file, and only then requests the full implementation.

### Commands

*   `cortex watch`: Starts the reactive daemon to keep the map in sync as you code.
*   `cortex sync`: Manually refreshes the architectural map and brain state.
*   `cortex prompt`: Copies the hyper-optimized system instruction to your clipboard.

## 🏗 Architecture

*   **The Map (`.cortex/map.jsonl`):** A JSON Lines rollup of your codebase structure.
*   **The Brain (`.cortex/brain.yaml`):** Persistent project state and "heat map" of recent changes.
*   **The Daemon:** A low-overhead background process powered by `watchdog` and `tree-sitter`.

---
Built for the next generation of software engineering.
