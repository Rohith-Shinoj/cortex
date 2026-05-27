#!/usr/bin/env bash
# Cortex Universal Installer - The "Caveman" Bootstrap
# Usage: curl -fsSL https://raw.githubusercontent.com/Rohith-Shinoj/cortex/main/install.sh | bash

set -e

echo "🧠 Starting Cortex Bootstrap..."

# 1. Environment Check
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: Python 3 is required."
    exit 1
fi

# 2. Dependency Management (The "Soul" of the install)
# We use --break-system-packages if needed, or target a local lib
echo "📦 Installing core dependencies..."
# Using --target to keep it portable and venv-free as requested
mkdir -p "$HOME/.cortex-app/lib"
pip3 install --target "$HOME/.cortex-app/lib" tree-sitter tree-sitter-python pathspec watchdog PyYAML click pyperclip --quiet

# 3. Setup Cortex Source
echo "📂 Setting up Cortex source..."
CORTEX_TMP=$(mktemp -d)
git clone https://github.com/Rohith-Shinoj/cortex.git "$CORTEX_TMP" --quiet
mkdir -p "$HOME/.cortex-app/src"
cp -r "$CORTEX_TMP/src/cortex" "$HOME/.cortex-app/src/"
rm -rf "$CORTEX_TMP"

# 4. Create Global Wrapper
echo "🔨 Creating global wrapper..."
mkdir -p "$HOME/.local/bin"
cat <<EOF > "$HOME/.local/bin/cortex"
#!/usr/bin/env bash
export PYTHONPATH="\$HOME/.cortex-app/lib:\$HOME/.cortex-app/src:\$PYTHONPATH"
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
cortex init
cortex sync

echo ""
echo "✅ Cortex is now active!"
echo "🚀 Background Sync: Run 'cortex watch &' to keep your map live."
echo "💡 Agent Trigger: Use '/cortex' in your AI Editor (Cursor/Windsurf) to activate the soul."
echo ""
echo "Close and reopen your terminal or run 'source ~/.bashrc' to finalize PATH."
