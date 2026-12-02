#!/bin/zsh
cd /Users/mac/scripts
python3 pplx_api.py > ~/scripts/pplx_api_log.txt 2>&1
echo "DONE exit=$?" >> ~/scripts/pplx_api_log.txt
