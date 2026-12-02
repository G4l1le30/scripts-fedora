#!/bin/zsh
cd /Users/mac/scripts
./perplexity_chat.py -v -t https://www.perplexity.ai/session/f5fe4d58-8505-4d84-8dee-08853d07b82b --timeout 60 > ~/scripts/pplx_view_out.txt 2>&1
echo "DONE exit=$?" >> ~/scripts/pplx_view_out.txt
