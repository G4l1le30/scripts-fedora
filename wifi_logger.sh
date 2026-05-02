#!/bin/bash

# Configuration
DURATION=300 # 5 minutes in seconds
INTERVAL=5   # Check every 5 seconds
OUTPUT_FILE="wifi_log_$(date +%Y%m%d_%H%M%S).txt"

# Ensure the output file is in the current directory
OUTPUT_PATH="./$OUTPUT_FILE"

echo "=========================================="
echo "    MAC WI-FI SIGNAL HEALTH LOGGER"
echo "=========================================="
echo "Logging for: 5 minutes"
echo "Interval: $INTERVAL seconds"
echo "Output: $OUTPUT_PATH"
echo "------------------------------------------"

# Write Header to Log
printf "%-10s | %-20s | %-5s | %-5s | %-4s | %-8s | %-5s | %-7s | %-12s | %-10s\n" \
       "Time" "SSID" "RSSI" "Noise" "SNR" "Channel" "MCS" "TxRate" "Ping (8.8.8.8)" "Status" > "$OUTPUT_PATH"

START_TIME=$(date +%s)
while [ $(( $(date +%s) - START_TIME )) -lt $DURATION ]; do
    # Get info from system_profiler (replaces wdutil which requires sudo)
    INFO=$(system_profiler SPAirPortDataType)
    CURRENT=$(echo "$INFO" | awk '/Current Network Information:/,/Other Local Wi-Fi Networks:/')
    
    # Extract values
    SSID=$(echo "$CURRENT" | awk '/Current Network Information:/ {getline; print $1}' | head -n 1 | tr -d ':')
    RSSI=$(echo "$CURRENT" | grep "Signal / Noise:" | awk '{print $4}' | tr -d '[:alpha:]')
    NOISE=$(echo "$CURRENT" | grep "Signal / Noise:" | awk '{print $7}' | tr -d '[:alpha:]')
    if [[ ! -z "$RSSI" && ! -z "$NOISE" ]]; then
        SNR=$((RSSI - NOISE))
    else
        SNR=""
    fi
    CHANNEL=$(echo "$CURRENT" | grep "Channel:" | awk '{print $2}')
    MCS=$(echo "$CURRENT" | grep "MCS Index:" | awk '{print $3}')
    TXRATE=$(echo "$CURRENT" | grep "Transmit Rate:" | awk '{print $3}')
    
    # Connectivity Check (Ping Google DNS)
    PING_TIME=$(ping -c 1 -W 500 8.8.8.8 2>/dev/null | grep "time=" | awk -F'time=' '{print $2}' | awk '{print $1}')
    if [ -z "$PING_TIME" ]; then
        STATUS="DISCONNECTED"
        PING_TIME="TIMEOUT"
    else
        STATUS="CONNECTED"
        PING_TIME="${PING_TIME}ms"
    fi

    # Log format
    TIMESTAMP=$(date '+%H:%M:%S')
    printf "%-10s | %-20s | %-5s | %-5s | %-4s | %-8s | %-5s | %-7s | %-12s | %-10s\n" \
           "$TIMESTAMP" "$SSID" "$RSSI" "$NOISE" "$SNR" "$CHANNEL" "$MCS" "$TXRATE" "$PING_TIME" "$STATUS" >> "$OUTPUT_PATH"

    # Screen output
    ELAPSED=$(( $(date +%s) - START_TIME ))
    echo -ne "Logging... [${ELAPSED}s / ${DURATION}s] SSID: ${SSID} | RSSI: ${RSSI}dBm | Ping: ${PING_TIME}     \r"
    
    sleep $INTERVAL
done

echo -e "\n------------------------------------------"
echo "Logging complete!"
echo "Analysis: If RSSI is lower than -70, you're likely too far from the router."
echo "Analysis: If Noise is high (>-90), there is interference."
echo "Analysis: Check the 'Status' column for any drops during the 5 minutes."
echo "=========================================="
