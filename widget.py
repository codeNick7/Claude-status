#!/usr/bin/env python3
"""Claude Code status menu bar widget."""

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

STATUS_FILE = Path.home() / ".claude" / "status-data" / "latest-status.json"
SESSIONS_DIR = Path.home() / ".claude" / "sessions"
CLAUDE_ICNS = Path("/Applications/Claude.app/Contents/Resources/electron.icns")

REFRESH_INTERVAL = 60
STALE_THRESHOLD = 7200
ICON_SIZE = 18   # icon drawn at this size, centred in the 22px bar slot
BAR_HEIGHT = 22

# ---------------------------------------------------------------------------
# macOS white-title helper
# pystray's _update_title() on macOS only calls setToolTip_() — icon.title is
# just a tooltip, not visible text. We directly call setAttributedTitle_() on
# the NSStatusItem button with white foreground color.
# ---------------------------------------------------------------------------

try:
    import AppKit as _AppKit
    import Foundation as _Foundation
    import objc as _objc

    class _TitleSetter(_Foundation.NSObject):
        @_objc.python_method
        def configure(self, button, text):
            self._button = button
            self._text = text
            return self

        def apply_(self, _):
            attrs = {
                _AppKit.NSForegroundColorAttributeName: _AppKit.NSColor.whiteColor(),
                _AppKit.NSFontAttributeName: _AppKit.NSFont.menuBarFontOfSize_(0),
            }
            astr = _Foundation.NSAttributedString.alloc().initWithString_attributes_(
                self._text, attrs)
            self._button.setAttributedTitle_(astr)

    _MACOS = True
except ImportError:
    _MACOS = False


def _set_title(icon: pystray.Icon, text: str) -> None:
    """Set visible menu bar text in white, dispatching to main thread as needed."""
    if not _MACOS:
        icon.title = text
        return
    try:
        button = icon._status_item.button()
        setter = _TitleSetter.alloc().init().configure(button, text)
        # wait=True when on the main thread (executes inline);
        # wait=False from background thread (queues on the main run loop)
        wait = _Foundation.NSThread.isMainThread()
        setter.performSelectorOnMainThread_withObject_waitUntilDone_(
            b'apply:', None, wait)
    except Exception:
        icon.title = text  # fallback


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

def count_sessions() -> int:
    if not SESSIONS_DIR.exists():
        return 0
    count = 0
    for path in SESSIONS_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text())
            pid = data.get("pid")
            if pid:
                os.kill(int(pid), 0)
                count += 1
        except (OSError, ValueError, json.JSONDecodeError):
            pass
    return count


def _parse_epoch(value) -> float | None:
    if not value:
        return None
    try:
        v = float(str(value))
        return v / 1000 if v > 1e12 else v
    except (ValueError, TypeError):
        pass
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def _fmt_time(seconds: float) -> str:
    s = int(seconds)
    if s <= 0:
        return "now"
    if s >= 86400:
        d, h = s // 86400, (s % 86400) // 3600
        return f"{d}d {h}h" if h else f"{d}d"
    if s >= 3600:
        h, m = s // 3600, (s % 3600) // 60
        return f"{h}h {m}m" if m else f"{h}h"
    return f"{s // 60}m" if s >= 60 else f"{s}s"


def load_status() -> dict:
    result: dict = {}
    try:
        raw = json.loads(STATUS_FILE.read_text())
        now = time.time()
        rl = raw.get("rate_limits", {})
        for api_key, out_key in [("five_hour", "5h"), ("seven_day", "7d")]:
            block = rl.get(api_key, {})
            used = block.get("used_percentage")
            if used is None:
                continue
            epoch = _parse_epoch(block.get("resets_at"))
            result[out_key] = {
                "used_pct": min(100.0, float(used)),
                "resets_in": _fmt_time(epoch - now) if epoch else None,
            }
        mtime = STATUS_FILE.stat().st_mtime
        result["updated_at"] = datetime.fromtimestamp(mtime).strftime("%H:%M:%S")
        result["stale"] = (now - mtime) > STALE_THRESHOLD
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        pass
    return result


# ---------------------------------------------------------------------------
# Icon
# ---------------------------------------------------------------------------

_icon_cache: Image.Image | None = None


def _claude_icon() -> Image.Image:
    """Load Claude's coloured app icon, centred in a BAR_HEIGHT square canvas."""
    global _icon_cache
    if _icon_cache is not None:
        return _icon_cache

    canvas = Image.new("RGBA", (BAR_HEIGHT, BAR_HEIGHT), (0, 0, 0, 0))
    if CLAUDE_ICNS.exists():
        try:
            img = Image.open(CLAUDE_ICNS).convert("RGBA")
            img = img.resize((ICON_SIZE, ICON_SIZE), Image.LANCZOS)
            offset = (BAR_HEIGHT - ICON_SIZE) // 2
            canvas.paste(img, (offset, offset), img)
            _icon_cache = canvas
            return canvas
        except Exception:
            pass

    # Fallback: Claude-orange circle
    draw = ImageDraw.Draw(canvas)
    r = ICON_SIZE // 2
    c = BAR_HEIGHT // 2
    draw.ellipse([c - r, c - r, c + r, c + r], fill=(204, 95, 53, 255))
    _icon_cache = canvas
    return canvas


# ---------------------------------------------------------------------------
# Menu
# ---------------------------------------------------------------------------

def _status_title(status: dict, sessions: int) -> str:
    parts = []
    for key in ("5h", "7d"):
        if key in status:
            parts.append(f"{key} {status[key]['used_pct']:.0f}%")
        else:
            parts.append(f"{key} --")
    parts.append(f"[{sessions}]")
    return "  ".join(parts)


def _bar(pct: float, width: int = 10) -> str:
    filled = round(pct / 100 * width)
    return "█" * filled + "░" * (width - filled)


def _build_menu(status: dict, sessions: int) -> pystray.Menu:
    items: list = []

    for key, label in [("5h", "5-hour limit"), ("7d", "Weekly limit")]:
        if key in status:
            block = status[key]
            pct = block["used_pct"]
            line = f"{label}:   {_bar(pct)}  {pct:.0f}% used"
            if block["resets_in"]:
                line += f"  · resets in {block['resets_in']}"
        else:
            line = f"{label}:   no data yet"
        items.append(pystray.MenuItem(line, None, enabled=False))

    items.append(pystray.MenuItem(f"Sessions:   {sessions} running", None, enabled=False))
    items.append(pystray.Menu.SEPARATOR)

    if "updated_at" in status:
        suffix = "  (stale — no active session)" if status.get("stale") else ""
        items.append(pystray.MenuItem(f"Updated: {status['updated_at']}{suffix}", None, enabled=False))
    else:
        items.append(pystray.MenuItem("Waiting for first Claude session…", None, enabled=False))

    items.append(pystray.Menu.SEPARATOR)
    items.append(pystray.MenuItem("Quit", lambda icon, _: icon.stop()))

    return pystray.Menu(*items)


# ---------------------------------------------------------------------------
# Widget
# ---------------------------------------------------------------------------

def _update(icon: pystray.Icon) -> None:
    sessions = count_sessions()
    status = load_status()
    _set_title(icon, _status_title(status, sessions))
    icon.menu = _build_menu(status, sessions)


def _refresh_loop(icon: pystray.Icon) -> None:
    while True:
        time.sleep(REFRESH_INTERVAL)
        _update(icon)


def main() -> None:
    sessions = count_sessions()
    status = load_status()
    title = _status_title(status, sessions)

    icon = pystray.Icon(
        name="claude-status",
        icon=_claude_icon(),          # coloured logo — set once, never changes
        title="",                     # tooltip only on macOS; white title set below
        menu=_build_menu(status, sessions),
    )

    # Set initial white title (we're on the main thread here)
    _set_title(icon, title)

    t = threading.Thread(target=_refresh_loop, args=(icon,), daemon=True)
    t.start()

    icon.run()


if __name__ == "__main__":
    main()
