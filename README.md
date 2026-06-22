# claude-status-widget

A macOS menu bar widget that shows your [Claude Code](https://claude.ai/code) usage at a glance — no browser tab needed.

![Menu bar showing Claude icon with 5h 17% · 7d 31% · [3]](docs/screenshot.png)

![Dropdown showing rate limit bars, session count, and last-updated time](docs/screenshot2.png)

## What it shows

```
 [Claude icon]  5h 58%  7d 28%  [1]
```

Click the icon to expand:

```
5-hour limit:   ██████░░░░  58% used  · resets in 1h 8m
Weekly limit:   ███░░░░░░░  28% used  · resets in 1d 17h
Sessions:       1 running
────────────────────────────────
Updated: 20:43:49
────────────────────────────────
Quit
```

- **5h** — % of your 5-hour rolling rate limit used and time until it resets
- **7d** — % of your weekly rate limit used and time until it resets
- **[N]** — number of running Claude Code sessions (validates each PID is live)
- Data refreshes every 60 seconds when at least one session is active; shows cached data otherwise

---

## How it works

Claude Code can pipe its internal status JSON to a custom shell command via the `statusLine` setting. This project installs a **bridge script** (`~/.claude/claude-status-bridge.sh`) as that command. Every time Claude Code fires its status update, the bridge atomically writes the rate-limit JSON to `~/.claude/status-data/latest-status.json`, then chains to whatever statusline command you had before — so your existing terminal status output is preserved.

The widget (`widget.py`) reads that file every 60 seconds and renders the results in the macOS menu bar.

---

## Compatibility

### Operating system

| Platform | Status |
|----------|--------|
| macOS 13 Ventura and later | ✅ Full support (white text + icon in menu bar) |
| macOS 12 Monterey | ✅ Should work (not tested) |
| macOS 11 Big Sur | ⚠️ Untested |
| Linux | ⚠️ Partial — icon and dropdown work; menu bar text appears as tooltip only |
| Windows | ⚠️ Partial — system tray icon and dropdown work; no persistent text |

### Claude Code

| Version | Status |
|---------|--------|
| Claude Code 1.x (current) | ✅ Tested |
| Earlier versions with `statusLine` config support | ✅ Should work |
| Versions without `statusLine` support | ❌ Bridge will not receive data |

To verify your Claude Code supports `statusLine`, check that `~/.claude/settings.json` accepts a `statusLine` key (install.py will confirm this).

### Python

| Version | Status |
|---------|--------|
| Python 3.10 – 3.14 | ✅ Supported |
| Python 3.9 and earlier | ❌ Not supported (`X \| Y` type syntax requires 3.10+) |

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/claude-status-widget
cd claude-status-widget
```

### 2. Create a virtual environment and install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**macOS note:** `pystray` pulls in `pyobjc` automatically on macOS, which is what drives the native menu bar integration. This is a ~30 MB install.

### 3. Run the one-time setup

```bash
python install.py
```

This script:
- Backs up your existing `~/.claude/settings.json` → `~/.claude/settings.json.bak`
- Saves any existing `statusLine` command to `~/.claude/claude-status-chain.conf` so it keeps working
- Installs the bridge script to `~/.claude/claude-status-bridge.sh`
- Updates `~/.claude/settings.json` to use the bridge as the new `statusLine` command
- Creates `~/.claude/status-data/` for the JSON data file

### 4. Start the widget

```bash
.venv/bin/python widget.py
```

The Claude icon will appear in your menu bar. Rate-limit data populates on your next Claude Code interaction.

---

## Launch at login (macOS)

### Option A — Login Items (simplest)

A `launch.sh` script is included in the repo. Go to **System Settings → General → Login Items → Open at Login → +** and select `launch.sh` from the cloned directory.

### Option B — launchd (runs in background, restarts on crash)

From inside the cloned directory, generate and load the plist in one step:

```bash
REPO="$(pwd)"
cat > ~/Library/LaunchAgents/com.user.claude-status.plist << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
    "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.user.claude-status</string>
    <key>ProgramArguments</key>
    <array>
        <string>$REPO/.venv/bin/python</string>
        <string>$REPO/widget.py</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardErrorPath</key>
    <string>/tmp/claude-status.log</string>
</dict>
</plist>
EOF
launchctl load ~/Library/LaunchAgents/com.user.claude-status.plist
```

---

## Uninstalling

### Remove the widget
Stop the widget process (click the icon → Quit, or kill the process). Remove the login item or launchd plist if you added one.

### Restore your Claude Code settings
```bash
# Option 1: restore the backup (replaces any changes you made after install)
cp ~/.claude/settings.json.bak ~/.claude/settings.json

# Option 2: remove the statusLine key manually
# Edit ~/.claude/settings.json and delete the "statusLine" block
```

### Remove bridge files
```bash
rm ~/.claude/claude-status-bridge.sh
rm ~/.claude/claude-status-chain.conf
rm -rf ~/.claude/status-data/
```

---

## Troubleshooting

**The widget starts but shows `5h --  7d -- [0]`**
The bridge hasn't received any data yet. Start or interact with a Claude Code session. The `statusLine` hook fires whenever Claude Code updates its status — typically at the start of a conversation or when rate limits change.

**I had a custom `statusLine` command before; it stopped working**
Check `~/.claude/claude-status-chain.conf` — it should contain your original command. If the file is missing or empty, edit it manually:
```bash
echo 'your-original-command' > ~/.claude/claude-status-chain.conf
```

**The menu bar shows only the icon, no text**
This is expected if you're not on macOS. On Linux/Windows, rate-limit info is available via the dropdown only. On macOS, ensure `pyobjc` installed correctly (`pip install pyobjc` inside your venv).

**The data is stale (shows "(stale — no active session)")**
The `updated_at` timestamp is more than 2 hours old. This is normal if you haven't run a Claude Code session recently — the data is from the last session and won't change until a new one starts.

**`install.py` fails with "settings.json not found"**
Make sure Claude Code has been run at least once so it creates `~/.claude/`. The `~/.claude/` directory must exist before installing.

---

## Project structure

```
claude-status-widget/
├── widget.py          — pystray menu bar application
├── bridge.sh          — statusline bridge (installed to ~/.claude/)
├── install.py         — one-time setup script
├── launch.sh          — convenience launcher for Login Items / launchd
├── requirements.txt   — Python dependencies
├── docs/
│   ├── screenshot.png     — menu bar widget in the menu bar
│   ├── screenshot2.png    — dropdown with rate limit bars
│   └── plan/
│       └── widget-plan.md
└── README.md
```

---

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| [pystray](https://github.com/moses-palmer/pystray) | ≥ 0.19.5 | System tray / menu bar icon |
| [Pillow](https://python-pillow.org/) | ≥ 10.0.0 | Image loading and resizing |
| pyobjc (macOS only) | auto-installed by pystray | AppKit / Foundation bindings for native menu bar text |

---

## License

MIT — see [LICENSE](LICENSE).
