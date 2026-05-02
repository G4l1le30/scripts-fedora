#!/usr/bin/env bash
# macOS Weekly Auto Clean Script
# Safe for small SSDs & dev environments

set -e

echo "=== macOS Auto Clean Started: $(date) ==="

# 1. Homebrew Cleanup
if command -v brew &>/dev/null; then
    echo "[*] Cleaning Homebrew cache & old versions..."
    brew cleanup -s
    brew autoremove
    # Optional: Clear cellars but keep currently installed versions
    # brew cleanup --prune=all
fi

# 2. System & User Logs
echo "[*] Cleaning user logs..."
rm -rf ~/Library/Logs/* 2>/dev/null || true

# 3. User Cache (excluding mozilla & ms-playwright as requested)
echo "[*] Cleaning user cache (excluding mozilla & ms-playwright)..."
find ~/Library/Caches \
    -mindepth 1 \
    -maxdepth 1 \
    ! -name "mozilla" \
    ! -name "ms-playwright" \
    -exec rm -rf {} + 2>/dev/null || true

# 4. System Cache
echo "[*] Cleaning system cache..."
sudo rm -rf /Library/Caches/* 2>/dev/null || true

# 5. Xcode Derived Data (Common for macOS devs)
if [ -d "$HOME/Library/Developer/Xcode/DerivedData" ]; then
    echo "[*] Cleaning Xcode DerivedData..."
    rm -rf ~/Library/Developer/Xcode/DerivedData/*
fi

# 6. Go module cache
if command -v go &>/dev/null; then
    echo "[*] Cleaning Go module cache..."
    go clean -modcache || true
fi

# 7. npm cache
if command -v npm &>/dev/null; then
    echo "[*] Cleaning npm cache..."
    npm cache clean --force || true
fi

# 8. Empty Trash
echo "[*] Emptying Trash..."
rm -rf ~/.Trash/* 2>/dev/null || true

echo "[*] Largest folders in Home (~)..."
sudo du -h -d 1 ~ 2>/dev/null | sort -hr | head -20

echo "[*] Largest folders in Data volume (/System/Volumes/Data)..."
sudo du -hxd1 /System/Volumes/Data 2>/dev/null | sort -hr | head -20

echo "[*] Largest folders in Root (/ - /dev/disk3s1s1)..."
sudo du -hxd1 / 2>/dev/null | sort -hr | head -20

echo "[*] Focus on /var..."
sudo du -sh -d 1 /var 2>/dev/null | sort -h

echo "=== macOS Auto Clean Finished: $(date) ==="

if command -v docker &>/dev/null; then
    docker system df
    echo "---List of all images stored on local system---"
    docker image ls
    echo "---List of all containers---"
    docker ps -a
fi

echo "-----------------------------------------------"
df -h /
