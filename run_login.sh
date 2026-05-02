#!/bin/bash
export PATH="/Users/mac/.pyenv/versions/3.11.14/bin:$PATH"
export HOME="/Users/mac"
cd /Users/mac/scripts
python loginS --headless "$@" >>cron_log.log 2>&1
