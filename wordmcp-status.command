
#!/bin/zsh

LABEL="com.rvr.word-mcp"
UID_NUM="$(id -u)"
DOMAIN="gui/${UID_NUM}/${LABEL}"
PORT=8765
HOST="100.76.78.83"
LOG="$HOME/.word-mcp/logs/server.err.log"

echo "========================================"
echo "         WORD MCP SERVER STATUS"
echo "========================================"

# LaunchAgent status
echo "\n[1] LaunchAgent"

if launchctl print "$DOMAIN" >/dev/null 2>&1; then
    STATE=$(launchctl print "$DOMAIN" | grep -m1 "state =" | awk '{print $3}')
    echo "  Registered : YES"
    echo "  State      : $STATE"
else
    echo "  Registered : NO"
fi

# Process status
echo "\n[2] Process"

PID=$(pgrep -f "word-mcp" | head -n 1)

if [[ -n "$PID" ]]; then
    echo "  Status     : RUNNING"
    echo "  PID        : $PID"
    ps -p "$PID" -o %cpu=,%mem=,etime=,comm= | \
        awk '{printf "  CPU        : %s%%\n  Memory     : %s%%\n  Uptime     : %s\n  Command    : %s\n", $1,$2,$3,$4}'
else
    echo "  Status     : NOT RUNNING"
fi

# Port status
echo "\n[3] Network"

if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "  Port       : $PORT"
    echo "  Status     : LISTENING"
    lsof -nP -iTCP:"$PORT" -sTCP:LISTEN | tail -n +2
else
    echo "  Port       : $PORT"
    echo "  Status     : NOT LISTENING"
fi

# Endpoint connectivity
echo "\n[4] Endpoint"

if nc -z -w 2 "$HOST" "$PORT" 2>/dev/null; then
    echo "  Host       : $HOST"
    echo "  Status     : REACHABLE"
else
    echo "  Host       : $HOST"
    echo "  Status     : UNREACHABLE"
fi

# Error log
echo "\n[5] Latest Error Log"

if [[ -f "$LOG" ]]; then
    tail -n 5 "$LOG"
else
    echo "  Log file not found."
fi

echo "\n========================================"

