# Claude Status Widget — Plan

## Goal
A macOS/Linux/Windows menu bar widget that shows Claude Code usage at a glance,
refreshing every 60s when sessions are active, showing cached data otherwise.

## Display (menu bar title)
`5h 55%  7d 72%  [2]`
- 5h: % remaining on 5-hour rate limit
- 7d: % remaining on weekly rate limit
- [N]: number of running Claude sessions

## Dropdown menu
- `5h limit:   ████░░░░  55% remaining  · resets in 1h 8m`
- `Weekly:     ██░░░░░░  28% remaining  · resets in 5d 3h`
- `Sessions:   2 running`
- separator
- `Updated: 14:23:05`  (or "stale" badge if > 2h old)
- separator
- `Quit`

## Data flow
1. Claude Code pipes JSON → bridge.sh → `~/.claude/status-data/latest-status.json`
2. bridge.sh also chains to user's original statusline command (terminal status preserved)
3. widget.py reads latest-status.json every 60s (only when sessions active)
4. Session count from `~/.claude/sessions/*.json` (validates PID is alive via os.kill)

## Files
```
claude-status/
├── widget.py        — pystray menu bar app
├── bridge.sh        — statusline bridge template (CHAINED_CMD placeholder)
├── install.py       — one-time setup: patches settings.json + writes chain config
└── requirements.txt — pystray, Pillow
```

## Install flow (for any user)
```bash
git clone https://github.com/you/claude-status-widget
cd claude-status-widget
pip install -r requirements.txt
python install.py     # patches ~/.claude/settings.json, writes bridge
python widget.py      # run widget (or add to login items)
```

## install.py steps
1. Read `~/.claude/settings.json`
2. Detect existing `statusLine.command` (save it)
3. Back up settings.json → settings.json.bak
4. Write `~/.claude/claude-status-chain.conf` with original command (if any)
5. Set `statusLine.command` → `sh ~/.claude/claude-status-bridge.sh`
6. Ensure `~/.claude/status-data/` exists

## bridge.sh steps
1. `input=$(cat)` — read JSON piped by Claude Code
2. Atomic write to `~/.claude/status-data/latest-status.json` via tmp+mv
3. If `~/.claude/claude-status-chain.conf` exists: pipe input to that command

## JSON structure (from Claude Code)
```json
{
  "rate_limits": {
    "five_hour":  { "used_percentage": 45, "resets_at": "<ISO or epoch>" },
    "seven_day":  { "used_percentage": 28, "resets_at": "<ISO or epoch>" }
  }
}
```

## TODO
- [x] Write bridge.sh
- [x] Write install.py
- [x] Write widget.py
- [x] Write requirements.txt
- [ ] Manual test: install, trigger a Claude session, verify latest-status.json written
- [ ] Manual test: widget shows correct values and refreshes
