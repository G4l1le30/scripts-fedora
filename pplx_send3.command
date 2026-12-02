#!/bin/zsh
cd /Users/mac/scripts
MSG="$(cat /Users/mac/scripts/msg356v3.txt)"
./perplexity_chat.py -t 'https://www.perplexity.ai/session/062212d9-399b-49f3-9035-a73029051871' -m "$MSG" -f subbab_3_5_6_v3.txt --timeout 150 > pplx_out3.txt 2>&1
echo "DONE exit=$?" >> pplx_out3.txt
