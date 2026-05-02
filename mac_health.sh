#!/bin/bash

# Mac System Health Check Script

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}=========================================="
echo -e "       MAC SYSTEM HEALTH REPORT"
echo -e "==========================================${NC}"
date

# 1. Hardware Information
echo -e "
${YELLOW}[ Hardware Information ]${NC}"
system_profiler SPHardwareDataType | grep -E "Model Name|Model Identifier|Processor Name|Total Number of Cores|Memory|Serial Number"

# 2. Battery Status (for Laptops)
echo -e "
${YELLOW}[ Battery Status ]${NC}"
if [[ $(system_profiler SPPowerDataType | grep "Battery Information") ]]; then
    pmset -g batt | grep -v "Now drawing from"
    system_profiler SPPowerDataType | grep -E "Cycle Count|Condition|Maximum Capacity" | sed 's/^[[:space:]]*//'
else
    echo "No battery detected (Desktop Mac)."
fi

# 3. Storage Usage
echo -e "
${YELLOW}[ Storage Usage ]${NC}"
df -h / | awk 'NR==1 || NR==2 {print $1, $2, $3, $4, $5}' | column -t

# 4. CPU & Memory Usage
echo -e "
${YELLOW}[ Resource Usage ]${NC}"
top -l 1 | grep -E "CPU usage|PhysMem"

# 5. System Load
echo -e "
${YELLOW}[ System Load ]${NC}"
uptime

# 6. Network Status
echo -e "
${YELLOW}[ Network Status ]${NC}"
networksetup -listallhardwareports | grep -A 1 "Hardware Port" | grep -v "\--"

echo -e "
${BLUE}==========================================${NC}"
