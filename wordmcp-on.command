#!/bin/zsh
# Nyalakan Word MCP server (LaunchAgent com.rvr.word-mcp)
LABEL="com.rvr.word-mcp"
UID_NUM="$(id -u)"
PLIST="$HOME/Library/LaunchAgents/${LABEL}.plist"
DOMAIN="gui/${UID_NUM}/${LABEL}"

launchctl enable "$DOMAIN" 2>/dev/null

if ! launchctl print "$DOMAIN" >/dev/null 2>&1; then
  launchctl bootstrap "gui/${UID_NUM}" "$PLIST" 2>/dev/null
  sleep 1
fi

launchctl kickstart -k "$DOMAIN" 2>/dev/null
sleep 2

if launchctl print "$DOMAIN" | grep -q "state = running"; then
  echo "Word MCP server menyala di 100.76.78.83:8765"
else
  echo "GAGAL menyalakan. Cek log: ~/.word-mcp/logs/server.err.log"
fi
