#!/bin/zsh
cd /Users/mac/scripts
python3 add_hermes_provider.py > /Users/mac/scripts/add_hermes_provider_out.txt 2>&1
echo "DONE exit=$?" >> /Users/mac/scripts/add_hermes_provider_out.txt
