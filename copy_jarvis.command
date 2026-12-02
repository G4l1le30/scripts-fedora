#!/bin/zsh
rm -rf /tmp/jarvis-mk37
mkdir -p /tmp/jarvis-mk37
rsync -a "/Users/mac/Documents/github/Jarvis-MK37/" /tmp/jarvis-mk37/ 2> /tmp/jarvis_rsync_err.txt
echo "exit=$?" >> /tmp/jarvis_rsync_err.txt
find /tmp/jarvis-mk37 -type f | wc -l >> /tmp/jarvis_rsync_err.txt
