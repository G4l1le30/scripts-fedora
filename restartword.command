#!/bin/zsh
osascript -e 'tell application "Microsoft Word" to quit saving yes' >/dev/null 2>&1
sleep 4
open -a "Microsoft Word" "/Users/mac/Downloads/Revisi 20261106 Skripsi_Joshua_Washington_Hutasoit_rujukan (3).docx"
sleep 12
echo done
