#!/bin/zsh
cd /Users/mac/scripts
python3 probe_chat.py > ~/scripts/probe_chat_out.txt 2>&1
echo "DONE exit=$?" >> ~/scripts/probe_chat_out.txt
