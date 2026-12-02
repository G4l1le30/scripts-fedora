#!/bin/zsh
cd /Users/mac/scripts
./perplexity_chat.py -m "$(cat /Users/mac/scripts/pplx_msg_bmkg.txt)" > ~/scripts/pplx_bmkg_out.txt 2>&1
echo "DONE exit=$?" >> ~/scripts/pplx_bmkg_out.txt
