#!/usr/bin/env python3
import subprocess
import sys

if len(sys.argv) < 2:
    print("Usage: k <process_name>")
    sys.exit(1)

name = sys.argv[1]
result = subprocess.run(["pgrep", name], capture_output=True, text=True)
pids = result.stdout.strip().split()

if not pids:
    print(f"No process found matching '{name}'")
    sys.exit(1)

print("Matching processes:")
for pid in pids:
    try:
        cmd = subprocess.run(
            ["ps", "-p", pid, "-o", "comm="], capture_output=True, text=True
        )
        cmd_name = cmd.stdout.strip()
        print(f"  {pid} {cmd_name}")
    except:
        print(f"  {pid}")

subprocess.run(["kill", "-9"] + pids)
print(f"Killed {len(pids)} process(es)")
