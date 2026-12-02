#!/bin/zsh
ls ~/Library/Application\ Support/Firefox > ~/scripts/tcc_test.txt 2>&1
echo "exit=$?" >> ~/scripts/tcc_test.txt
