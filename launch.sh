#!/bin/sh
# Convenience launcher — run this script directly or add it to macOS Login Items.
# System Settings → General → Login Items → Open at Login → + → select this file
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
exec "$DIR/.venv/bin/python" "$DIR/widget.py"
