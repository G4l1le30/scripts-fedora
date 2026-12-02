#!/bin/zsh
# Jalankan perintah panjang di background, tahan sleep, tahan putus SSH.
# Pakai: ./poc_bg.sh <label> <perintah...>
# Contoh: POC_CWD=/Users/mac/poc/poc-cve-2024-38475/CVE-2024-38475 ./poc_bg.sh lab38475 python3 CVE-2024-38475.py
# POC_CWD opsional: direktori kerja proses, dipakai kalau skrip memanggil wordlist dengan path relatif.
set -e

LABEL="${1:?label wajib, contoh: lab38475}"
shift

RUN_DIR="$HOME/poc-runs/$LABEL"
mkdir -p "$RUN_DIR"
LOG="$RUN_DIR/run.log"
PIDF="$RUN_DIR/run.pid"

if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then
  echo "sudah jalan, pid $(cat "$PIDF"), log $LOG"
  exit 0
fi

# caffeinate -i mencegah macOS tidur selama proses ini hidup.
# nohup melepas dari SIGHUP saat sesi SSH ditutup.
cd "${POC_CWD:-$RUN_DIR}"
nohup caffeinate -i "$@" > "$LOG" 2>&1 &
echo $! > "$PIDF"
disown 2>/dev/null || true

sleep 2
PID=$(cat "$PIDF")
if kill -0 "$PID" 2>/dev/null; then
  echo "mulai: pid $PID"
  echo "log  : $LOG"
  echo "cek  : ps -p $PID -o pid,etime,command"
  echo "stop : kill $PID"
else
  if [ -s "$LOG" ]; then
    echo "proses sudah selesai dalam 2 detik (job pendek), log:"
    tail -20 "$LOG"
    exit 0
  fi
  echo "gagal start, log kosong: $LOG"
  exit 1
fi
