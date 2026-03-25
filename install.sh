#!/bin/bash
# install.sh — One-command setup for Premiere Pro CLI on macOS
#
# What this does:
#   1. Installs the CEP bridge panel into Adobe's extensions folder
#   2. Enables unsigned CEP extensions (required for custom panels)
#   3. Installs the Python CLI tool (ppro command)
#
# Usage:
#   git clone https://github.com/beausterling/adobe-premiere-pro-cli.git
#   cd premiere-pro-cli
#   ./install.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CEP_SRC="$SCRIPT_DIR/cep-bridge"
CEP_DEST="$HOME/Library/Application Support/Adobe/CEP/extensions/PremiereCLIBridge"

echo "=================================="
echo "  Premiere Pro CLI — Installer"
echo "=================================="
echo ""

# ── Check prerequisites ──────────────────────────────────────────────────────

# macOS only
if [[ "$(uname)" != "Darwin" ]]; then
    echo "Error: This tool is macOS only."
    exit 1
fi

# Python 3.9+
if ! command -v python3 &>/dev/null; then
    echo "Error: Python 3 is required. Install via: brew install python"
    exit 1
fi

PY_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PY_MAJOR=$(echo "$PY_VERSION" | cut -d. -f1)
PY_MINOR=$(echo "$PY_VERSION" | cut -d. -f2)

if [[ "$PY_MAJOR" -lt 3 ]] || [[ "$PY_MAJOR" -eq 3 && "$PY_MINOR" -lt 9 ]]; then
    echo "Error: Python 3.9+ required (found $PY_VERSION)"
    exit 1
fi

echo "✓ Python $PY_VERSION"

# pip
if ! python3 -m pip --version &>/dev/null; then
    echo "Error: pip is required. Install via: python3 -m ensurepip"
    exit 1
fi

echo "✓ pip available"

# ── Step 1: Install CEP Bridge Panel ─────────────────────────────────────────

echo ""
echo "Step 1: Installing CEP bridge panel into Premiere Pro..."

mkdir -p "$HOME/Library/Application Support/Adobe/CEP/extensions"

# Remove old install if present
if [ -d "$CEP_DEST" ] || [ -L "$CEP_DEST" ]; then
    rm -rf "$CEP_DEST"
    echo "  Removed previous installation"
fi

# Copy (not symlink) so the repo can be moved/deleted without breaking it
cp -R "$CEP_SRC" "$CEP_DEST"
echo "  Installed to: $CEP_DEST"

# ── Step 2: Enable Unsigned CEP Extensions ───────────────────────────────────

echo ""
echo "Step 2: Enabling unsigned CEP extensions..."

for v in 9 10 11 12 13 14; do
    defaults write com.adobe.CSXS.$v PlayerDebugMode 1 2>/dev/null
done

echo "  Enabled for CSXS versions 9-14"

# ── Step 3: Install Python CLI ───────────────────────────────────────────────

echo ""
echo "Step 3: Installing ppro CLI tool..."

cd "$SCRIPT_DIR"
python3 -m pip install -e . --quiet 2>&1

# Verify
if command -v ppro &>/dev/null; then
    echo "  Installed: $(which ppro)"
else
    echo "  Installed (may need to restart terminal or add pip scripts to PATH)"
fi

# ── Done ─────────────────────────────────────────────────────────────────────

echo ""
echo "=================================="
echo "  Installation complete!"
echo "=================================="
echo ""
echo "Next steps:"
echo ""
echo "  1. Quit Premiere Pro completely if it's running"
echo "  2. Reopen Premiere Pro"
echo "  3. Go to: Window > Extensions > MCP Bridge"
echo "  4. Click 'Start Bridge'"
echo "  5. Test from terminal: ppro ping"
echo ""
echo "Quick commands:"
echo "  ppro                  # Interactive REPL"
echo "  ppro proj info        # Show project info"
echo "  ppro tl info          # Show active sequence"
echo "  ppro --help           # Full command list"
echo ""
