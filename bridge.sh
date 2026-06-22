#!/bin/sh
# claude-status bridge
# Claude Code pipes its status JSON here. We save it for the widget, then
# forward to the original statusline command so terminal output still works.

input=$(cat)

# Atomic write — avoids the widget reading a half-written file
_out="$HOME/.claude/status-data/latest-status.json"
_tmp=$(mktemp "${_out}.XXXXXX")
printf '%s' "$input" > "$_tmp" && mv "$_tmp" "$_out"

# Chain to whatever statusline command the user had before install.py ran
_chain="$HOME/.claude/claude-status-chain.conf"
if [ -f "$_chain" ]; then
    _cmd=$(cat "$_chain")
    [ -n "$_cmd" ] && printf '%s' "$input" | eval "$_cmd"
fi
