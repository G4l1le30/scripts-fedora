#!/bin/zsh
cd /Users/mac/scripts
python3 pplx_dump.py "https://www.perplexity.ai/session/f5fe4d58-8505-4d84-8dee-08853d07b82b" > ~/scripts/pplx_dump_log.txt 2>&1
echo "DONE exit=$?" >> ~/scripts/pplx_dump_log.txt
