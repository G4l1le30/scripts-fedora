#!/bin/zsh
# Matikan Word MCP server (LaunchAgent com.rvr.word-mcp) sampai dinyalakan lagi
LABEL="com.rvr.word-mcp"
UID_NUM="$(id -u)"

if launchctl print "gui/${UID_NUM}/${LABEL}" >/dev/null 2>&1; then
  launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null
  sleep 1
fi

if launchctl print "gui/${UID_NUM}/${LABEL}" >/dev/null 2>&1; then
  echo "GAGAL: server masih terdaftar."
else
  echo "Word MCP server dimatikan. Nyalakan lagi dengan ~/scripts/wordmcp-on.command"
fi
