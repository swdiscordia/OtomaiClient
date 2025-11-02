#!/usr/bin/env python3
"""
Dump Dofus.exe IL2CPP using frida-il2cpp-bridge CLI directly.

This script spawns Ankama Launcher, waits for dofus.exe, then uses
frida-il2cpp-bridge CLI to dump IL2CPP. This is the most reliable method.
"""

import frida
import json
import sys
import time
import os
import subprocess
from pathlib import Path
from typing import Optional


class DofusDumperBridgeDirect:
    def __init__(self, output_dir: str = "Frida/dumps"):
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
        # Check if package is installed (even if CLI has issues)
        try:
            import json
            import os
            from pathlib import Path
            
            # Check npm global location
            npm_global = Path(os.environ.get("APPDATA", "")) / "npm" / "node_modules" / "frida-il2cpp-bridge"
            if npm_global.exists():
                print(f"[+] frida-il2cpp-bridge package found at: {npm_global}")
                return True
            
            # Also check if we can use npx (will handle package resolution)
            result = subprocess.run(
                ["npx", "--yes", "frida-il2cpp-bridge", "--version"],
                capture_output=True,
                timeout=10,
                shell=True
            )
            if result.returncode == 0 or "frida-il2cpp-bridge" in str(result.stderr):
                print(f"[+] frida-il2cpp-bridge accessible via npx")
                return True
            return False
        except Exception as e:
            print(f"[-] Error checking frida-il2cpp-bridge: {e}")
            return False
    
    def dump_with_bridge(self, dofus_pid: int) -> bool:
        """Use frida-il2cpp-bridge CLI to dump."""
        print("[*] Using frida-il2cpp-bridge CLI for dump...")
        print(f"[*] This may take several minutes. Please wait...")
        
        try:
            # First wait a bit more for IL2CPP to fully initialize
            print("[*] Waiting 15 seconds for IL2CPP to initialize...")
            time.sleep(15)
            
            # Try npx first (more reliable), fallback to npm exec
            cmd = [
                "npx", "--yes", "frida-il2cpp-bridge",
                "-n", str(dofus_pid),
                "dump",
                "--out-dir", str(self.output_dir),
                "--cs-output", "tree"
            ]
            
            print(f"[*] Running: {' '.join(cmd)}")
            print(f"[*] Output directory: {self.output_dir}")
            
            result = subprocess.run(
                cmd, 
                timeout=600,  # 10 minute timeout
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            if result.stdout:
                print(result.stdout)
            if result.stderr:
                print(result.stderr, file=sys.stderr)
            
            if result.returncode == 0:
                print(f"[+] Dump completed! Check {self.output_dir}")
                
                # List generated files
                json_files = list(self.output_dir.glob("*.json"))
                cs_files = list(self.output_dir.glob("**/*.cs"))
                
                if json_files:
                    print(f"[+] Found {len(json_files)} JSON dump file(s)")
                if cs_files:
                    print(f"[+] Found {len(cs_files)} C# file(s)")
                
                return True
            else:
                print(f"[-] Bridge CLI failed with exit code {result.returncode}")
                return False
                
        except subprocess.TimeoutExpired:
            print("[-] Bridge CLI timed out (10 minutes)")
            return False
        except Exception as e:
            print(f"[-] Error running bridge CLI: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def run(self, launcher_path: Optional[str] = None, wait_after_attach: int = 15) -> bool:
        """Main execution flow."""
        # Check for bridge
        # Note: Even if CLI check fails, we can still try with npx
        # npx will download and run if needed
        print("[*] Note: Using npx to run frida-il2cpp-bridge (will auto-download if needed)")
        
        # Find launcher if not provided
        if not launcher_path:
            launcher_path = self.find_ankama_launcher()
            if not launcher_path:
                print("[-] Could not find Ankama Launcher")
                print("[*] Please provide the path manually:")
                print("    python dump_dofus_bridge_direct.py \"C:\\Path\\To\\Ankama Launcher.exe\"")
                return False
        
        print(f"[+] Using launcher: {launcher_path}")
        
        # Spawn launcher
        print(f"[*] Spawning Ankama Launcher...")
        try:
            launcher_pid = self.device.spawn([launcher_path])
            print(f"[+] Launcher spawned (PID: {launcher_pid})")
            self.device.resume(launcher_pid)
            print("[*] Launcher started, waiting for dofus.exe...")
        except Exception as e:
            print(f"[-] Error spawning launcher: {e}")
            return False
        
        # Wait for dofus.exe
        dofus_pid = self.wait_for_dofus(launcher_pid)
        if not dofus_pid:
            return False
        
        print(f"[+] Dofus.exe found! PID: {dofus_pid}")
        
        # Wait for IL2CPP initialization
        print(f"[*] Waiting {wait_after_attach} seconds for IL2CPP initialization...")
        time.sleep(wait_after_attach)
        
        # Dump using bridge
        success = self.dump_with_bridge(dofus_pid)
        
        return success


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Dump Dofus.exe IL2CPP using frida-il2cpp-bridge")
    parser.add_argument("launcher_path", nargs="?", help="Path to Ankama Launcher.exe")
    parser.add_argument("--wait", type=int, default=15, help="Seconds to wait after attaching (default: 15)")
    parser.add_argument("--output-dir", default="Frida/dumps", help="Output directory for dumps (default: Frida/dumps)")
    
    args = parser.parse_args()
    
    dumper = DofusDumperBridgeDirect(output_dir=args.output_dir)
    success = dumper.run(args.launcher_path, wait_after_attach=args.wait)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

