#!/bin/zsh
cd /Users/mac/scripts
./perplexity_chat.py --headless --timeout 120 "Security research question, answer with citations. For CVE-2026-81795 (WordPress plugin Page Visits Counter Lite, versions <= 1.2.3, unauthenticated stored XSS): (a) which AJAX parameter carries the payload, (b) which rendering sink outputs it unescaped, (c) does the plugin public WordPress nonce stop an anonymous attacker, (d) which version fixed it and what changed in the fix, (e) is the CVSS 7.1 with user interaction, and who is the researcher. Answer in English, max 180 words, include source URLs." > /Users/mac/scripts/pplx_out1.txt 2>&1
echo "DONE exit=$?" >> /Users/mac/scripts/pplx_out1.txt
