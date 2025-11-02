# PowerShell script to dump dofus.exe using Frida CLI
# This script spawns Ankama Launcher and attaches to dofus.exe when it starts

param(
    [string]$LauncherPath = ""
)

# Find launcher if not provided
if ([string]::IsNullOrEmpty($LauncherPath)) {
    $commonPaths = @(
        "$env:LOCALAPPDATA\Programs\Ankama Launcher\Ankama Launcher.exe",
        "$env:LOCALAPPDATA\Ankama\Launcher\Ankama Launcher.exe",
        "$env:APPDATA\Ankama\Launcher\Ankama Launcher.exe",
        "C:\Program Files (x86)\Ankama\Launcher\Ankama Launcher.exe",
        "C:\Program Files\Ankama\Launcher\Ankama Launcher.exe"
    )
    
    foreach ($path in $commonPaths) {
        if (Test-Path $path) {
            $LauncherPath = $path
            break
        }
    }
}

if ([string]::IsNullOrEmpty($LauncherPath) -or -not (Test-Path $LauncherPath)) {
    Write-Host "[-] Ankama Launcher not found" -ForegroundColor Red
    Write-Host "[*] Please provide the path manually:" -ForegroundColor Yellow
    Write-Host "    .\dump_dofus_cli.ps1 -LauncherPath 'C:\Path\To\Ankama Launcher.exe'" -ForegroundColor Yellow
    exit 1
}

Write-Host "[+] Found launcher at: $LauncherPath" -ForegroundColor Green
Write-Host "[*] Spawning launcher and waiting for dofus.exe..." -ForegroundColor Yellow

# Method 1: Use frida-ps to wait for dofus.exe, then attach
Write-Host "[*] Waiting for dofus.exe to start..." -ForegroundColor Yellow

$timeout = 120
$startTime = Get-Date
$dofusPid = $null

while ($null -eq $dofusPid -and ((Get-Date) - $startTime).TotalSeconds -lt $timeout) {
    $processes = frida-ps | Select-String "dofus"
    if ($processes) {
        # Extract PID from frida-ps output
        $dofusPid = ($processes -split '\s+')[1]
        Write-Host "[+] Found dofus.exe (PID: $dofusPid)" -ForegroundColor Green
        break
    }
    Start-Sleep -Seconds 2
}

if ($null -eq $dofusPid) {
    Write-Host "[-] Timeout: dofus.exe did not start" -ForegroundColor Red
    exit 1
}

# Attach and dump
Write-Host "[*] Attaching to dofus.exe and dumping IL2CPP..." -ForegroundColor Yellow
$scriptPath = Join-Path $PSScriptRoot "dump_dofus_simple.js"

# Run frida with the script
frida -n "dofus.exe" -l $scriptPath --stdio

