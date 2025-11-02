#!/bin/bash
# Simple script to dump dofus.exe using Frida CLI
# This script spawns Ankama Launcher and attaches to dofus.exe when it starts

LAUNCHER_PATH="${1:-$HOME/.local/share/Ankama/Launcher/Ankama Launcher.exe}"

echo "[*] Looking for Ankama Launcher..."
if [ ! -f "$LAUNCHER_PATH" ]; then
    echo "[-] Launcher not found at: $LAUNCHER_PATH"
    echo "[*] Common locations:"
    echo "    Windows: C:/Program Files (x86)/Ankama/Launcher/Ankama Launcher.exe"
    echo "    Windows: %LOCALAPPDATA%/Ankama/Launcher/Ankama Launcher.exe"
    exit 1
fi

echo "[+] Found launcher at: $LAUNCHER_PATH"
echo "[*] Spawning launcher..."

# Spawn the launcher
frida -f "$LAUNCHER_PATH" -l dump_dofus_simple.js --stdio

