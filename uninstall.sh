#!/bin/bash
# uninstall.sh — Remove Premiere Pro CLI and CEP bridge panel
#
# Usage: ./uninstall.sh

set -e

CEP_DEST="$HOME/Library/Application Support/Adobe/CEP/extensions/PremiereCLIBridge"

echo "Uninstalling Premiere Pro CLI..."

# Remove CEP panel
if [ -d "$CEP_DEST" ] || [ -L "$CEP_DEST" ]; then
    rm -rf "$CEP_DEST"
    echo "  Removed CEP bridge panel"
else
    echo "  CEP bridge panel not found (already removed)"
fi

# Uninstall Python package
if python3 -m pip show cli-anything-premiere-pro &>/dev/null; then
    python3 -m pip uninstall cli-anything-premiere-pro -y --quiet
    echo "  Removed ppro CLI"
else
    echo "  ppro CLI not found (already removed)"
fi

echo ""
echo "Done. Restart Premiere Pro to complete removal."
echo ""
echo "Note: CEP debug mode flags are left enabled (harmless)."
echo "To disable: defaults delete com.adobe.CSXS.12 PlayerDebugMode"
