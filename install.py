#!/usr/bin/env python3
"""
One-time setup for claude-status widget.

What it does:
  1. Backs up ~/.claude/settings.json
  2. Saves any existing statusline command to ~/.claude/claude-status-chain.conf
     so bridge.sh can chain to it (your terminal status line keeps working)
  3. Installs bridge.sh as the new statusline command
  4. Creates ~/.claude/status-data/ if needed
"""

import json
import shutil
import stat
from pathlib import Path

CLAUDE_DIR = Path.home() / ".claude"
SETTINGS_FILE = CLAUDE_DIR / "settings.json"
BRIDGE_SRC = Path(__file__).parent / "bridge.sh"
BRIDGE_DEST = CLAUDE_DIR / "claude-status-bridge.sh"
CHAIN_CONF = CLAUDE_DIR / "claude-status-chain.conf"
STATUS_DATA_DIR = CLAUDE_DIR / "status-data"


def main():
    # Pre-flight checks
    if not CLAUDE_DIR.exists():
        print("ERROR: ~/.claude/ not found. Is Claude Code installed?")
        raise SystemExit(1)

    if not BRIDGE_SRC.exists():
        print(f"ERROR: bridge.sh not found at {BRIDGE_SRC}")
        raise SystemExit(1)

    # Ensure status-data dir exists
    STATUS_DATA_DIR.mkdir(exist_ok=True)
    print(f"✓ {STATUS_DATA_DIR}")

    # Load existing settings
    settings: dict = {}
    if SETTINGS_FILE.exists():
        try:
            settings = json.loads(SETTINGS_FILE.read_text())
        except json.JSONDecodeError as e:
            print(f"WARNING: could not parse settings.json ({e}), will create fresh")

    # Detect (and preserve) existing statusline command
    existing_cmd: str = ""
    sl = settings.get("statusLine", {})
    if isinstance(sl, dict) and sl.get("type") == "command":
        cmd = sl.get("command", "").strip()
        # Don't chain back to ourselves
        if cmd and "claude-status-bridge" not in cmd:
            existing_cmd = cmd

    if existing_cmd:
        print(f"  Found existing statusline: {existing_cmd}")
        CHAIN_CONF.write_text(existing_cmd)
        print(f"✓ Chain config written → {CHAIN_CONF}")
    else:
        # Remove stale chain config if re-running install
        if CHAIN_CONF.exists():
            CHAIN_CONF.unlink()
        print("  No existing statusline to chain.")

    # Back up settings.json
    if SETTINGS_FILE.exists():
        backup = SETTINGS_FILE.with_suffix(".json.bak")
        shutil.copy2(SETTINGS_FILE, backup)
        print(f"✓ Settings backed up → {backup}")

    # Install bridge script
    shutil.copy2(BRIDGE_SRC, BRIDGE_DEST)
    BRIDGE_DEST.chmod(
        BRIDGE_DEST.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
    )
    print(f"✓ Bridge installed → {BRIDGE_DEST}")

    # Patch settings.json
    settings["statusLine"] = {
        "type": "command",
        "command": f"sh {BRIDGE_DEST}",
    }
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2) + "\n")
    print(f"✓ settings.json updated")

    print()
    print("Installation complete.")
    print()
    print("Rate-limit data will appear after your next Claude Code interaction.")
    print("Start the widget:")
    print(f"  python {Path(__file__).parent / 'widget.py'}")


if __name__ == "__main__":
    main()
