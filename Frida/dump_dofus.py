#!/usr/bin/env python3
"""
Dump Dofus.exe IL2CPP using Frida.

This script spawns Ankama Launcher and attaches to the child dofus.exe process
to dump IL2CPP metadata.
"""

import frida
import json
import sys
import time
import os
from pathlib import Path
from typing import Optional


class DofusDumper:
    def __init__(self, output_dir: str = "dumps"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session: Optional[frida.Session] = None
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
            # Check for dofus.exe processes
            for process in self.device.enumerate_processes():
                name = process.name.lower()
                # Look for dofus.exe (could be "dofus.exe", "Dofus.exe", etc.)
                if "dofus" in name and name.endswith(".exe"):
                    # Make sure it's not the launcher itself
                    if process.pid != launcher_pid:
                        print(f"[+] Found dofus.exe (PID: {process.pid})")
                        return process.pid
            
            time.sleep(1)
        
        print(f"[-] Timeout: dofus.exe did not start within {timeout} seconds")
        return None
    
    def spawn_launcher_with_child_gating(self, launcher_path: str) -> Optional[int]:
        """Spawn Ankama Launcher with child gating enabled."""
        print(f"[*] Spawning Ankama Launcher: {launcher_path}")
        
        try:
            pid = self.device.spawn([launcher_path])
            print(f"[+] Launcher spawned (PID: {pid})")
            
            # Enable child gating to intercept child processes
            self.session = self.device.attach(pid)
            print("[*] Attached to launcher with child gating")
            
            # Resume the process to let it start
            self.device.resume(pid)
            print("[*] Resumed launcher process")
            
            return pid
        except Exception as e:
            print(f"[-] Error spawning launcher: {e}")
            return None
    
    def attach_to_dofus(self, dofus_pid: int) -> bool:
        """Attach Frida to dofus.exe process."""
        try:
            print(f"[*] Attaching to dofus.exe (PID: {dofus_pid})...")
            
            # Detach from launcher if attached
            if self.session:
                try:
                    self.session.detach()
                except:
                    pass
            
            # Attach to dofus.exe
            self.session = self.device.attach(dofus_pid)
            print("[+] Attached to dofus.exe")
            return True
        except Exception as e:
            print(f"[-] Error attaching to dofus.exe: {e}")
            return False
    
    def dump_il2cpp(self) -> bool:
        """Dump IL2CPP metadata from dofus.exe."""
        if not self.session:
            print("[-] No active session")
            return False
        
        print("[*] Starting IL2CPP dump...")
        
        # Try to load frida-il2cpp-bridge first if available
        js_code = """
        // Try to load frida-il2cpp-bridge from npm module
        let bridgeLoaded = false;
        try {
            // Try to load from global npm location
            const fs = require('fs');
            const path = require('path');
            
            // Common npm global paths
            const os = require('os');
            const homedir = os.homedir();
            const npmPaths = [
                path.join(homedir, '.npm-global', 'node_modules', 'frida-il2cpp-bridge', 'dist', 'index.js'),
                path.join(homedir, 'AppData', 'Roaming', 'npm', 'node_modules', 'frida-il2cpp-bridge', 'dist', 'index.js'),
                path.join(homedir, 'AppData', 'Local', 'npm-cache', '_npx', 'frida-il2cpp-bridge', 'dist', 'index.js'),
            ];
            
            for (const bridgePath of npmPaths) {
                try {
                    if (fs.existsSync(bridgePath)) {
                        const bridgeCode = fs.readFileSync(bridgePath, 'utf8');
                        eval(bridgeCode);
                        console.log("[+] frida-il2cpp-bridge loaded from: " + bridgePath);
                        bridgeLoaded = true;
                        break;
                    }
                } catch (e) {
                    // Continue to next path
                }
            }
            
            if (!bridgeLoaded) {
                // Try direct require (if module is in path)
                try {
                    const bridge = require('frida-il2cpp-bridge');
                    console.log("[+] frida-il2cpp-bridge module loaded via require");
                    bridgeLoaded = true;
                } catch (e) {
                    console.log("[*] frida-il2cpp-bridge not available, trying direct Il2Cpp access");
                }
            }
        } catch (e) {
            console.log("[*] frida-il2cpp-bridge not available, trying direct Il2Cpp access");
            console.log("[*] Error: " + e.toString());
        }
        
        // Wait for IL2CPP to initialize
        function waitForIl2Cpp() {
            return new Promise((resolve, reject) => {
                const maxAttempts = 120;  // Increased to 2 minutes
                let attempts = 0;
                
                const checkIl2Cpp = () => {
                    attempts++;
                    try {
                        // Check for Il2Cpp global
                        if (typeof Il2Cpp !== 'undefined') {
                            if (Il2Cpp.perform || Il2Cpp.domain) {
                                console.log("[+] IL2CPP detected! Attempt: " + attempts);
                                resolve();
                                return;
                            }
                        }
                        
                        // Also check for native symbols that indicate IL2CPP
                        try {
                            const il2cppModule = Process.findModuleByName("GameAssembly.dll");
                            if (il2cppModule) {
                                console.log("[*] GameAssembly.dll found, IL2CPP may be initializing... (attempt " + attempts + ")");
                            }
                        } catch (e) {}
                        
                        if (attempts >= maxAttempts) {
                            reject(new Error("IL2CPP not found after " + maxAttempts + " attempts (2 minutes). The game may still be loading."));
                        } else {
                            if (attempts % 10 === 0) {
                                console.log("[*] Waiting for IL2CPP... (attempt " + attempts + "/" + maxAttempts + ")");
                            }
                            setTimeout(checkIl2Cpp, 1000);
                        }
                    } catch (e) {
                        if (attempts >= maxAttempts) {
                            reject(e);
                        } else {
                            setTimeout(checkIl2Cpp, 1000);
                        }
                    }
                };
                
                checkIl2Cpp();
            });
        }
        
        // Simple IL2CPP dump
        function dumpIl2Cpp() {
            try {
                // Try Il2Cpp.perform first (frida-il2cpp-bridge style)
                if (typeof Il2Cpp.perform === 'function') {
                    Il2Cpp.perform(function() {
                        dumpIl2CppInternal();
                    });
                } else if (typeof Il2Cpp.domain !== 'undefined') {
                    // Direct access to domain
                    dumpIl2CppInternal();
                } else {
                    throw new Error("Il2Cpp object not properly initialized");
                }
                
                function dumpIl2CppInternal() {
                    const result = {
                        version: Il2Cpp.version || "unknown",
                        domain: Il2Cpp.domain ? Il2Cpp.domain.name() : "unknown",
                        assemblies: [],
                        classes: []
                    };
                    
                    if (!Il2Cpp.domain) {
                        send(JSON.stringify({error: "Il2Cpp.domain is undefined"}));
                        return;
                    }
                    
                    // Get assemblies
                    Il2Cpp.domain.assemblies.forEach(function(assembly) {
                        const assemblyInfo = {
                            name: assembly.name(),
                            image: assembly.image.name(),
                            classes: []
                        };
                        
                        try {
                            assembly.image.classes.forEach(function(klass) {
                                const classInfo = {
                                    name: klass.name(),
                                    namespace: klass.namespace(),
                                    fields: [],
                                    methods: []
                                };
                                
                                try {
                                    klass.fields.forEach(function(field) {
                                        classInfo.fields.push({
                                            name: field.name(),
                                            type: field.type().name(),
                                            offset: field.offset()
                                        });
                                    });
                                } catch (e) {}
                                
                                try {
                                    klass.methods.forEach(function(method) {
                                        classInfo.methods.push({
                                            name: method.name(),
                                            virtualAddress: method.virtualAddress.toString(),
                                            parameters: []
                                        });
                                        
                                        try {
                                            method.parameters.forEach(function(param) {
                                                classInfo.methods[classInfo.methods.length - 1].parameters.push({
                                                    name: param.name(),
                                                    type: param.type().name()
                                                });
                                            });
                                        } catch (e) {}
                                    });
                                } catch (e) {}
                                
                                assemblyInfo.classes.push(classInfo);
                            });
                        } catch (e) {}
                        
                        result.assemblies.push(assemblyInfo);
                    });
                    
                    send(JSON.stringify(result));
                }
            } catch (e) {
                send(JSON.stringify({error: e.toString(), stack: e.stack}));
            }
        }
        
        // Main execution
        waitForIl2Cpp()
            .then(function() {
                console.log("[+] IL2CPP found, starting dump...");
                dumpIl2Cpp();
            })
            .catch(function(error) {
                console.log("[-] Error: " + error.toString());
                send(JSON.stringify({error: error.toString()}));
            });
        """
        
        try:
            script = self.session.create_script(js_code)
            
            dump_data = None
            dump_received = False
            
            def on_message(message, data):
                nonlocal dump_data, dump_received
                if message['type'] == 'send':
                    payload = message.get('payload', '')
                    if isinstance(payload, str):
                        try:
                            dump_data = json.loads(payload)
                            dump_received = True
                        except json.JSONDecodeError:
                            print(f"[*] Received: {payload}")
                elif message['type'] == 'error':
                    print(f"[-] Script error: {message['stack']}")
                    dump_received = True
            
            script.on('message', on_message)
            script.load()
            
            # Wait for dump to complete (max 5 minutes)
            timeout = 300
            start_time = time.time()
            while not dump_received and (time.time() - start_time) < timeout:
                time.sleep(0.5)
            
            if dump_data:
                if 'error' in dump_data:
                    print(f"[-] Dump error: {dump_data['error']}")
                    return False
                
                # Save dump
                output_file = self.output_dir / f"dofus_dump_{int(time.time())}.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(dump_data, f, indent=2, ensure_ascii=False)
                
                print(f"[+] Dump saved to: {output_file}")
                print(f"[+] Found {len(dump_data.get('assemblies', []))} assemblies")
                return True
            else:
                print("[-] No dump data received")
                return False
                
        except Exception as e:
            print(f"[-] Error during dump: {e}")
            return False
    
    def run(self, launcher_path: Optional[str] = None) -> bool:
        """Main execution flow."""
        # Find launcher if not provided
        if not launcher_path:
            launcher_path = self.find_ankama_launcher()
            if not launcher_path:
                print("[-] Could not find Ankama Launcher")
                print("[*] Please provide the path manually:")
                print("    python dump_dofus.py \"C:\\Path\\To\\Ankama Launcher.exe\"")
                return False
        
        # Spawn launcher
        launcher_pid = self.spawn_launcher_with_child_gating(launcher_path)
        if not launcher_pid:
            return False
        
        # Wait for dofus.exe
        dofus_pid = self.wait_for_dofus(launcher_pid)
        if not dofus_pid:
            return False
        
        # Attach to dofus.exe
        if not self.attach_to_dofus(dofus_pid):
            return False
        
        # Wait a bit for IL2CPP to initialize
        print("[*] Waiting for IL2CPP initialization (this may take 30-60 seconds)...")
        time.sleep(10)
        
        # Dump IL2CPP
        success = self.dump_il2cpp()
        
        # Cleanup
        if self.session:
            try:
                self.session.detach()
            except:
                pass
        
        return success


def main():
    launcher_path = sys.argv[1] if len(sys.argv) > 1 else None
    
    dumper = DofusDumper(output_dir="dumps")
    success = dumper.run(launcher_path)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

