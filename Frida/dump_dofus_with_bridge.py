#!/usr/bin/env python3
"""
Dump Dofus.exe IL2CPP using Frida with frida-il2cpp-bridge.

This version uses frida-il2cpp-bridge for more comprehensive dumps.
"""

import frida
import json
import sys
import time
import os
import subprocess
from pathlib import Path
from typing import Optional


class DofusDumperBridge:
    def __init__(self, output_dir: str = "dumps"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.device = frida.get_local_device()
        
    def find_ankama_launcher(self) -> Optional[str]:
        """Find Ankama Launcher executable."""
        common_paths = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ankama Launcher" / "Ankama Launcher.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Ankama" / "Launcher" / "Ankama Launcher.exe",
            Path(os.environ.get("APPDATA", "")) / "Ankama" / "Launcher" / "Ankama Launcher.exe",
            Path("C:/Program Files (x86)/Ankama/Launcher/Ankama Launcher.exe"),
            Path("C:/Program Files/Ankama/Launcher/Ankama Launcher.exe"),
        ]
        
        for path in common_paths:
            if path.exists():
                return str(path)
        
        return None
    
    def wait_for_dofus(self, launcher_pid: int, timeout: int = 120) -> Optional[int]:
        """Wait for dofus.exe to be spawned from launcher."""
        print(f"[*] Waiting for dofus.exe to start (timeout: {timeout}s)...")
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            for process in self.device.enumerate_processes():
                name = process.name.lower()
                if "dofus" in name and name.endswith(".exe"):
                    if process.pid != launcher_pid:
                        print(f"[+] Found dofus.exe (PID: {process.pid})")
                        return process.pid
            
            time.sleep(1)
        
        print(f"[-] Timeout: dofus.exe did not start within {timeout} seconds")
        return None
    
    def check_frida_il2cpp_bridge(self) -> bool:
        """Check if frida-il2cpp-bridge is available."""
        try:
            result = subprocess.run(
                ["npm", "exec", "--", "frida-il2cpp-bridge", "--version"],
                capture_output=True,
                timeout=5,
                shell=True
            )
            return result.returncode == 0
        except:
            return False
    
    def dump_with_bridge_cli(self, dofus_pid: int) -> bool:
        """Use frida-il2cpp-bridge CLI to dump."""
        print("[*] Using frida-il2cpp-bridge CLI for dump...")
        
        try:
            cmd = [
                "npm", "exec", "--", "frida-il2cpp-bridge",
                "-n", str(dofus_pid),
                "dump",
                "--out-dir", str(self.output_dir),
                "--cs-output", "tree"
            ]
            
            print(f"[*] Running: {' '.join(cmd)}")
            result = subprocess.run(cmd, timeout=600)  # 10 minute timeout
            
            if result.returncode == 0:
                print(f"[+] Dump completed! Check {self.output_dir}")
                return True
            else:
                print(f"[-] Bridge CLI failed with exit code {result.returncode}")
                return False
                
        except subprocess.TimeoutExpired:
            print("[-] Bridge CLI timed out")
            return False
        except Exception as e:
            print(f"[-] Error running bridge CLI: {e}")
            return False
    
    def run(self, launcher_path: Optional[str] = None) -> bool:
        """Main execution flow."""
        # Check for bridge
        if not self.check_frida_il2cpp_bridge():
            print("[-] frida-il2cpp-bridge not found")
            print("[*] Install it with: npm install -g frida-il2cpp-bridge")
            print("[*] Falling back to basic dump...")
            return False
        
        # Find launcher if not provided
        if not launcher_path:
            launcher_path = self.find_ankama_launcher()
            if not launcher_path:
                print("[-] Could not find Ankama Launcher")
                print("[*] Please provide the path manually:")
                print("    python dump_dofus_with_bridge.py \"C:\\Path\\To\\Ankama Launcher.exe\"")
                return False
        
        # Spawn launcher
        print(f"[*] Spawning Ankama Launcher: {launcher_path}")
        try:
            launcher_pid = self.device.spawn([launcher_path])
            print(f"[+] Launcher spawned (PID: {launcher_pid})")
            self.device.resume(launcher_pid)
        except Exception as e:
            print(f"[-] Error spawning launcher: {e}")
            return False
        
        # Wait for dofus.exe
        dofus_pid = self.wait_for_dofus(launcher_pid)
        if not dofus_pid:
            return False
        
        # Wait for IL2CPP initialization
        print("[*] Waiting for IL2CPP initialization...")
        time.sleep(10)
        
        # Dump using bridge
        success = self.dump_with_bridge_cli(dofus_pid)
        
        return success


def main():
    launcher_path = sys.argv[1] if len(sys.argv) > 1 else None
    
    dumper = DofusDumperBridge(output_dir="dumps")
    success = dumper.run(launcher_path)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

