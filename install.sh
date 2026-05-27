#!/usr/bin/env bash
# Cortex Universal Installer - The "Caveman" Bootstrap
# Usage: curl -fsSL https://raw.githubusercontent.com/Rohith-Shinoj/cortex/main/install.sh | bash

set -e

echo "🧠 Starting Cortex Bootstrap..."

# 1. Environment & Tools Check
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: Python 3 is required."
    exit 1
fi

INSTALL_DIR="$HOME/.cortex-app"
mkdir -p "$INSTALL_DIR"

# 2. Virtual Environment Setup (Fast & Isolated)
echo "📦 Setting up isolated environment..."
if command -v uv &> /dev/null; then
    echo "Using 'uv' for lightning-fast installation..."
    uv venv "$INSTALL_DIR/venv" --quiet
    source "$INSTALL_DIR/venv/bin/activate"
    uv pip install tree-sitter tree-sitter-python pathspec watchdog PyYAML click pyperclip --quiet
else
    echo "Using 'venv'..."
    python3 -m venv "$INSTALL_DIR/venv"
    source "$INSTALL_DIR/venv/bin/activate"
    pip install tree-sitter tree-sitter-python pathspec watchdog PyYAML click pyperclip --quiet
fi

# 3. Setup Cortex Source
echo "📂 Cloning Cortex source..."
CORTEX_TMP=$(mktemp -d)
git clone https://github.com/Rohith-Shinoj/cortex.git "$CORTEX_TMP" --quiet
cp -r "$CORTEX_TMP/src/cortex" "$INSTALL_DIR/src/"
rm -rf "$CORTEX_TMP"

# 4. Create Global Wrapper
echo "🔨 Creating global binary..."
mkdir -p "$HOME/.local/bin"
cat <<EOF > "$HOME/.local/bin/cortex"
#!/usr/bin/env bash
source "$INSTALL_DIR/venv/bin/activate"
export PYTHONPATH="$INSTALL_DIR/src:\$PYTHONPATH"
python3 -m cortex.cli "\$@"
EOF
chmod +x "$HOME/.local/bin/cortex"

# 5. PATH Update
if [[ ":$PATH:" != *":$HOME/.local/bin:"* ]]; then
    echo "Updating PATH in .bashrc..."
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
    export PATH="$HOME/.local/bin:$PATH"
fi

# 6. Repository Initialization
echo "✨ Initializing Cortex in current directory..."
# Use the newly created binary
"$HOME/.local/bin/cortex" init
"$HOME/.local/bin/cortex" sync

# 7. Start the Silent Daemon
echo "👻 Starting background daemon..."
"$HOME/.local/bin/cortex" watch --daemon

echo ""
echo "✅ Cortex is now active!"
echo "🚀 The background daemon is running. Your map will update automatically on save."
echo "💡 Agent Trigger: Use '/cortex' in your AI Editor (Cursor/Windsurf) to activate the soul."
echo ""
echo "Note: Run 'source ~/.bashrc' if 'cortex' command is not found in this session."
