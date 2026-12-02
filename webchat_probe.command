#!/bin/zsh
cd /Users/mac/scripts
for s in perplexity deepseek chatgpt; do
  /usr/bin/env python3 webchat.py --probe --headless --site $s
done > ~/scripts/webchat_probe_out.txt 2>&1
echo "DONE exit=$?" >> ~/scripts/webchat_probe_out.txt
