#!/bin/zsh
cd /Users/mac/scripts
python3 webchat.py --batch perplexity,deepseek,chatgpt --probe --headless > ~/scripts/webchat_batch_out.txt 2>&1
echo "DONE exit=$?" >> ~/scripts/webchat_batch_out.txt
