#!/usr/bin/env python3
"""
Dump Dofus.exe IL2CPP using only Frida native API (no bridge).

This script uses Frida's native API to directly call IL2CPP functions
from GameAssembly.dll.
"""

import frida
import json
import sys
import time
import os
from pathlib import Path
from typing import Optional

# ANSI color codes for Windows
try:
    import colorama
    colorama.init()
    GREEN = colorama.Fore.GREEN
    YELLOW = colorama.Fore.YELLOW
    RED = colorama.Fore.RED
    BLUE = colorama.Fore.BLUE
    CYAN = colorama.Fore.CYAN
    MAGENTA = colorama.Fore.MAGENTA
    RESET = colorama.Style.RESET_ALL
    BRIGHT = colorama.Style.BRIGHT
except ImportError:
    # Fallback if colorama not available
    GREEN = YELLOW = RED = BLUE = CYAN = MAGENTA = RESET = BRIGHT = ""


class DofusNativeDumper:
    def __init__(self, output_dir: str = "Frida/dumps"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session: Optional[frida.Session] = None
        self.launcher_session: Optional[frida.Session] = None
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
    
    def log(self, message: str, level: str = "info"):
        """Print colored log message."""
        timestamp = time.strftime("%H:%M:%S")
        if level == "success":
            print(f"{GREEN}{BRIGHT}[{timestamp}] [+] {message}{RESET}")
        elif level == "info":
            print(f"{CYAN}[{timestamp}] [*] {message}{RESET}")
        elif level == "warning":
            print(f"{YELLOW}[{timestamp}] [!] {message}{RESET}")
        elif level == "error":
            print(f"{RED}{BRIGHT}[{timestamp}] [-] {message}{RESET}")
        elif level == "step":
            print(f"{BLUE}{BRIGHT}[{timestamp}] [>] {message}{RESET}")
        elif level == "debug":
            print(f"{MAGENTA}[{timestamp}] [D] {message}{RESET}")
        else:
            print(f"[{timestamp}] {message}")
    
    def wait_for_dofus(self, launcher_pid: int, timeout: int = 120) -> Optional[int]:
        """Wait for dofus.exe to appear in process list (launcher will launch it normally)."""
        self.log(f"Waiting for dofus.exe to start (timeout: {timeout}s)...", "info")
        self.log("Monitoring process list for dofus.exe...", "debug")
        
        start_time = time.time()
        last_check_time = start_time
        
        while time.time() - start_time < timeout:
            # Simply check for dofus.exe in process list (no child gating needed)
            for process in self.device.enumerate_processes():
                name = process.name.lower()
                # Look for dofus.exe (could be "dofus.exe", "Dofus.exe", etc.)
                if "dofus" in name and name.endswith(".exe"):
                    # Make sure it's not the launcher itself
                    if process.pid != launcher_pid:
                        self.log(f"Found dofus.exe (PID: {process.pid})", "success")
                        # Give it a moment to fully initialize
                        time.sleep(2)
                        return process.pid
            
            # Log progress every 10 seconds
            if time.time() - last_check_time >= 10:
                elapsed = int(time.time() - start_time)
                self.log(f"Still waiting for dofus.exe... ({elapsed}s elapsed)", "info")
                self.log("Make sure you launch Dofus from the launcher GUI", "debug")
                last_check_time = time.time()
            
            time.sleep(1)
        
        self.log(f"Timeout: dofus.exe did not start within {timeout} seconds", "error")
        self.log("Make sure you manually launched Dofus from the launcher", "info")
        return None
    
    def spawn_launcher_with_hook(self, launcher_path: str) -> Optional[int]:
        """Spawn Ankama Launcher WITHOUT hooking it - just let it run normally."""
        self.log(f"Spawning Ankama Launcher (no hook - will attach to dofus.exe directly)", "step")
        self.log(f"Launcher path: {launcher_path}", "debug")
        
        try:
            # Simply spawn and resume the launcher - don't hook it
            # This avoids detection issues and lets the launcher run normally
            pid = self.device.spawn([launcher_path])
            self.log(f"Launcher spawned (PID: {pid})", "success")
            
            # Resume launcher immediately - let it run normally
            self.device.resume(pid)
            self.log("Launcher resumed - it should display its GUI normally", "success")
            
            # Wait a bit for launcher to start
            self.log("Waiting for launcher to initialize...", "info")
            time.sleep(3)
            
            # Verify launcher is running
            try:
                processes = self.device.enumerate_processes()
                launcher_running = any(p.pid == pid for p in processes)
                if launcher_running:
                    self.log(f"Launcher is running (PID: {pid}) - GUI should be visible", "success")
                else:
                    self.log("WARNING: Launcher exited quickly - may already be running", "warning")
                    # Try to find existing launcher instance
                    for p in processes:
                        if "ankama" in p.name.lower() and "launcher" in p.name.lower():
                            self.log(f"Found existing launcher instance (PID: {p.pid})", "info")
                            pid = p.pid
                            launcher_running = True
                            break
                    
                    if not launcher_running:
                        self.log("No launcher process found", "error")
                        return None
            except Exception as e:
                self.log(f"Warning: Could not verify launcher status: {e}", "warning")
            
            # Don't hook the launcher - just return its PID
            # We'll attach directly to dofus.exe when it appears
            self.log("Launcher running - waiting for it to start dofus.exe...", "info")
            self.log("NOTE: We will attach directly to dofus.exe when it launches", "info")
            
            return pid
        except Exception as e:
            self.log(f"Error spawning launcher: {e}", "error")
            return None
    
    def handle_launcher_message(self, message, data):
        """Handle messages from launcher hook."""
        if message['type'] == 'send':
            payload = message.get('payload', '')
            # Check if it's a child process notification
            if 'child' in payload.lower() or 'dofus' in payload.lower():
                self.log(f"Launcher child event: {payload}", "info")
            else:
                self.log(f"Launcher: {payload}", "debug")
        elif message['type'] == 'error':
            self.log(f"Launcher hook error: {message.get('stack', '')}", "error")
    
    def attach_to_dofus(self, dofus_pid: int) -> bool:
        """Attach Frida to dofus.exe process."""
        try:
            self.log(f"Attaching to dofus.exe (PID: {dofus_pid})...", "step")
            self.session = self.device.attach(dofus_pid)
            self.log("Successfully attached to dofus.exe", "success")
            return True
        except Exception as e:
            self.log(f"Error attaching to dofus.exe: {e}", "error")
            return False
    
    def dump_il2cpp_native(self) -> bool:
        """Dump IL2CPP using Frida native API to call IL2CPP functions."""
        if not self.session:
            self.log("No active session", "error")
            return False
        
        self.log("Starting IL2CPP dump using Frida native API...", "step")
        
        # JavaScript code that uses Frida native API to call IL2CPP functions
        js_code = """
        // Main function - wrapped to avoid return statement issues
        (function() {
            // Find GameAssembly.dll
            let gameAssembly = null;
            try {
                gameAssembly = Process.findModuleByName("GameAssembly.dll");
                if (!gameAssembly) {
                    // Try alternate names
                    const modules = Process.enumerateModules();
                    for (let mod of modules) {
                        if (mod.name.toLowerCase().includes("gameassembly") || 
                            mod.name.toLowerCase().includes("il2cpp")) {
                            gameAssembly = mod;
                            console.log("[+] Found IL2CPP module: " + mod.name);
                            break;
                        }
                    }
                    } else {
                        console.log("[STEP] Found GameAssembly.dll at: " + gameAssembly.base);
                    }
            } catch (e) {
                console.log("[-] Error finding GameAssembly.dll: " + e);
                send(JSON.stringify({error: "GameAssembly.dll not found: " + e.toString()}));
                return;
            }
            
            if (!gameAssembly) {
                send(JSON.stringify({error: "GameAssembly.dll not found"}));
                return;
            }
            
            // Wait for IL2CPP to initialize by checking for common IL2CPP functions
            function waitForIl2CppInit() {
                return new Promise((resolve, reject) => {
                const maxAttempts = 180;  // Increased to 3 minutes
                let attempts = 0;
                
                const checkInit = () => {
                    attempts++;
                    try {
                        // Try multiple methods to find the function
                        let domainGet = null;
                        
                        // Method 1: findExportByName with module name
                        try {
                            domainGet = Module.findExportByName(gameAssembly.name, "il2cpp_domain_get");
                            if (domainGet && !domainGet.isNull()) {
                                console.log("[SUCCESS] IL2CPP functions found via findExportByName! Attempt: " + attempts);
                                resolve({domainGet: domainGet, version: null});
                                return;
                            }
                        } catch (e) {}
                        
                        // Method 2: Try getExportByName on module
                        try {
                            const mod = Process.getModuleByName(gameAssembly.name);
                            if (mod) {
                                domainGet = mod.getExportByName("il2cpp_domain_get");
                                if (domainGet && !domainGet.isNull()) {
                                    console.log("[SUCCESS] IL2CPP functions found via getExportByName! Attempt: " + attempts);
                                    resolve({domainGet: domainGet, version: null});
                                    return;
                                }
                            }
                        } catch (e) {}
                        
                        // Method 3: Check if il2cpp_init has been called (hook it if needed)
                        // For now, just check if domain_get exists
                        
                        if (!domainGet) {
                            if (attempts >= maxAttempts) {
                                reject(new Error("IL2CPP functions not found after " + maxAttempts + " attempts (3 minutes). The game may need more time to initialize."));
                            } else {
                                if (attempts % 10 === 0) {
                                    console.log("[INFO] Waiting for IL2CPP functions... (attempt " + attempts + "/" + maxAttempts + ")");
                                    // Try to see what exports are available
                                    try {
                                        const exports = Module.enumerateExports(gameAssembly.name);
                                        const il2cppExports = exports.filter(exp => exp.name && exp.name.startsWith("il2cpp_"));
                                        console.log("[DEBUG] Currently " + il2cppExports.length + " il2cpp_* exports available");
                                    } catch (e) {}
                                }
                                setTimeout(checkInit, 1000);
                            }
                        }
                    } catch (e) {
                        if (attempts >= maxAttempts) {
                            reject(e);
                        } else {
                            setTimeout(checkInit, 1000);
                        }
                    }
                };
                
                checkInit();
            });
            }
            
            // Resolve IL2CPP function pointers
            function resolveIl2CppFunctions() {
                const funcs = {};
                const funcNames = [
                    "il2cpp_domain_get",
                    "il2cpp_domain_get_assemblies",
                    "il2cpp_assembly_get_image",
                    "il2cpp_image_get_name",
                    "il2cpp_image_get_class_count",
                    "il2cpp_image_get_classes",
                    "il2cpp_class_get_name",
                    "il2cpp_class_get_namespace",
                    "il2cpp_class_get_methods",
                    "il2cpp_class_get_method_count",
                    "il2cpp_method_get_name",
                    "il2cpp_method_get_param_count",
                    "il2cpp_method_get_param",
                    "il2cpp_method_get_return_type",
                    "il2cpp_type_get_name",
                    "il2cpp_type_get_type",
                    "il2cpp_version",
                    // Alternative functions that might exist
                    "il2cpp_image_get_class",
                    "il2cpp_class_get_image",
                    "il2cpp_class_get_parent",
                    "il2cpp_class_get_nesting_type",
                    "il2cpp_class_get_interfaces",
                    "il2cpp_class_get_fields",
                    "il2cpp_class_get_field_count",
                    "il2cpp_field_get_name",
                    "il2cpp_field_get_type",
                    "il2cpp_field_get_flags",
                    "il2cpp_field_get_offset",
                    "il2cpp_field_static_get_value",
                    "il2cpp_field_get_value",
                ];
                
                console.log("[DEBUG] Resolving IL2CPP functions from: " + gameAssembly.name);
                console.log("[DEBUG] Module base: " + gameAssembly.base + ", size: " + gameAssembly.size);
                
                // First, enumerate all exports to see what's available
                try {
                    const exports = Module.enumerateExports(gameAssembly.name);
                    console.log("[INFO] Found " + exports.length + " exports in " + gameAssembly.name);
                    
                    // List all il2cpp_* exports
                    const il2cppExports = exports.filter(exp => exp.name.startsWith("il2cpp_"));
                    console.log("[INFO] Found " + il2cppExports.length + " il2cpp_* exports");
                    
                    if (il2cppExports.length > 0) {
                        console.log("[DEBUG] Sample il2cpp exports: " + il2cppExports.slice(0, 10).map(e => e.name).join(", "));
                    }
                } catch (e) {
                    console.log("[WARN] Could not enumerate exports: " + e.toString());
                }
                
                // Try multiple resolution methods
                for (let name of funcNames) {
                    try {
                        let addr = null;
                        
                        // Method 1: Module.findExportByName (current)
                        try {
                            addr = Module.findExportByName(gameAssembly.name, name);
                            if (addr && !addr.isNull()) {
                                funcs[name] = addr;
                                console.log("[DEBUG] Found via findExportByName: " + name + " at " + addr);
                                continue;
                            }
                        } catch (e) {}
                        
                        // Method 2: Try getExportByName on module object
                        try {
                            const mod = Process.getModuleByName(gameAssembly.name);
                            if (mod) {
                                addr = mod.getExportByName(name);
                                if (addr && !addr.isNull()) {
                                    funcs[name] = addr;
                                    console.log("[DEBUG] Found via mod.getExportByName: " + name + " at " + addr);
                                    continue;
                                }
                            }
                        } catch (e) {}
                        
                        // Method 3: Try findExportByName without module name (global search)
                        try {
                            addr = Module.findExportByName(null, name);
                            if (addr && !addr.isNull()) {
                                // Verify it's in the right module range
                                const addrValue = ptr(addr).toInt32();
                                const baseValue = gameAssembly.base.toInt32();
                                const endValue = baseValue + gameAssembly.size;
                                
                                if (addrValue >= baseValue && addrValue <= endValue) {
                                    funcs[name] = addr;
                                    console.log("[DEBUG] Found via global search: " + name + " at " + addr);
                                    continue;
                                }
                            }
                        } catch (e) {}
                        
                        console.log("[WARN] Function not found: " + name);
                    } catch (e) {
                        console.log("[WARN] Error resolving " + name + ": " + e.toString());
                    }
                }
                
                console.log("[INFO] Resolved " + Object.keys(funcs).length + " functions");
                
                // Debug: show what we found
                for (let name in funcs) {
                    const addr = funcs[name];
                    console.log("[DEBUG] Function " + name + ":");
                    console.log("[DEBUG]   Address: " + addr);
                    console.log("[DEBUG]   Type: " + typeof addr);
                    console.log("[DEBUG]   IsNull: " + (addr.isNull ? addr.isNull() : "method not available"));
                    console.log("[DEBUG]   ToString: " + addr.toString());
                    
                    // Verify address is within module range
                    try {
                        const addrValue = ptr(addr).toInt32();
                        const baseValue = gameAssembly.base.toInt32();
                        const endValue = baseValue + gameAssembly.size;
                        console.log("[DEBUG]   In range: " + (addrValue >= baseValue && addrValue <= endValue));
                        
                        // Try to read memory at address to verify it's executable
                        try {
                            const code = Memory.readByteArray(ptr(addr), 4);
                            console.log("[DEBUG]   First 4 bytes: " + code);
                        } catch (e) {
                            console.log("[WARN]   Cannot read memory at address: " + e.toString());
                        }
                    } catch (e) {
                        console.log("[WARN]   Error verifying address: " + e.toString());
                    }
                }
                
                return funcs;
            }
            
            // Main dump function
            function dumpIl2CppNative() {
                try {
                    const funcs = resolveIl2CppFunctions();
                    
                    console.log("[DEBUG] Checking il2cpp_domain_get: " + (funcs.il2cpp_domain_get ? funcs.il2cpp_domain_get.toString() : "null"));
                    if (!funcs.il2cpp_domain_get) {
                        send(JSON.stringify({error: "il2cpp_domain_get not found. Available functions: " + Object.keys(funcs).join(", ")}));
                        return;
                    }
                    
                    // Verify it's a valid pointer
                    if (funcs.il2cpp_domain_get.isNull && funcs.il2cpp_domain_get.isNull()) {
                        send(JSON.stringify({error: "il2cpp_domain_get is null pointer"}));
                        return;
                    }
                    
                    console.log("[DEBUG] il2cpp_domain_get pointer: " + funcs.il2cpp_domain_get);
                    console.log("[DEBUG] Pointer type: " + typeof funcs.il2cpp_domain_get);
                    console.log("[DEBUG] Is null: " + (funcs.il2cpp_domain_get.isNull ? funcs.il2cpp_domain_get.isNull() : "N/A"));
                    
                    // Define function signatures
                    const Il2CppDomain = "pointer";
                    const Il2CppAssembly = "pointer";
                    const Il2CppImage = "pointer";
                    const Il2CppClass = "pointer";
                    const Il2CppMethod = "pointer";
                    
                    // Get domain - declare outside try block so it's accessible later
                    let domain = null;
                    try {
                        const domainGetAddr = funcs.il2cpp_domain_get;
                        console.log("[DEBUG] Creating NativeFunction for il2cpp_domain_get");
                        console.log("[DEBUG] Address value: " + domainGetAddr);
                        console.log("[DEBUG] Address type: " + typeof domainGetAddr);
                        
                        // Ensure we have a valid pointer
                        let validPointer = null;
                        if (domainGetAddr) {
                            // Try to convert to ptr if needed
                            if (typeof domainGetAddr === 'number') {
                                validPointer = ptr(domainGetAddr);
                                console.log("[DEBUG] Converted number to ptr: " + validPointer);
                            } else if (domainGetAddr.isNull && typeof domainGetAddr.isNull === 'function') {
                                if (domainGetAddr.isNull()) {
                                    send(JSON.stringify({error: "il2cpp_domain_get pointer is null"}));
                                    return;
                                }
                                validPointer = domainGetAddr;
                            } else {
                                // Try to use as-is or convert
                                try {
                                    validPointer = ptr(domainGetAddr);
                                    console.log("[DEBUG] Converted to ptr: " + validPointer);
                                } catch (e) {
                                    validPointer = domainGetAddr;
                                    console.log("[DEBUG] Using as-is: " + validPointer);
                                }
                            }
                        }
                        
                        if (!validPointer) {
                            send(JSON.stringify({error: "il2cpp_domain_get pointer is null or invalid"}));
                            return;
                        }
                        
                        // Verify pointer is in valid range
                        try {
                            const addrValue = ptr(validPointer).toInt32();
                            const baseValue = gameAssembly.base.toInt32();
                            const endValue = baseValue + gameAssembly.size;
                            
                            if (addrValue < baseValue || addrValue > endValue) {
                                console.log("[WARN] Address " + addrValue + " is outside module range [" + baseValue + "-" + endValue + "]");
                            } else {
                                console.log("[DEBUG] Address is within module range");
                            }
                        } catch (e) {
                            console.log("[WARN] Could not verify address range: " + e.toString());
                        }
                        
                        // Create NativeFunction with explicit calling convention
                        console.log("[DEBUG] Creating NativeFunction...");
                        let DomainGet = null;
                        try {
                            // Try with default calling convention first
                            DomainGet = new NativeFunction(validPointer, Il2CppDomain, []);
                            console.log("[DEBUG] NativeFunction created successfully");
                        } catch (e) {
                            console.log("[WARN] Failed to create NativeFunction: " + e.toString());
                            // Try with explicit calling convention for Windows x64
                            try {
                                DomainGet = new NativeFunction(validPointer, Il2CppDomain, [], 'win64');
                                console.log("[DEBUG] NativeFunction created with win64 calling convention");
                            } catch (e2) {
                                send(JSON.stringify({error: "Failed to create NativeFunction: " + e.toString() + ", " + e2.toString()}));
                                return;
                            }
                        }
                        
                        console.log("[DEBUG] Calling il2cpp_domain_get...");
                        domain = DomainGet();
                        console.log("[DEBUG] Domain pointer returned: " + domain);
                    
                        // Check domain result
                        if (!domain) {
                            send(JSON.stringify({error: "Failed to get IL2CPP domain - returned null/undefined"}));
                            return;
                        }
                        
                        if (domain.isNull && typeof domain.isNull === 'function' && domain.isNull()) {
                            send(JSON.stringify({error: "Failed to get IL2CPP domain - returned null pointer"}));
                            return;
                        }
                        
                        console.log("[SUCCESS] Got IL2CPP domain at: " + domain);
                    } catch (e) {
                        console.log("[ERROR] Exception details: " + e.toString());
                        console.log("[ERROR] Stack: " + (e.stack || "no stack"));
                        send(JSON.stringify({
                            error: "Error calling il2cpp_domain_get",
                            message: e.toString(),
                            stack: e.stack || "no stack trace"
                        }));
                        return;
                    }
                    
                    // Verify domain was successfully obtained before continuing
                    if (!domain) {
                        send(JSON.stringify({error: "Domain is null - cannot continue dump"}));
                        return;
                    }
                    
                    // Get version
                    let version = "unknown";
                    if (funcs.il2cpp_version) {
                        try {
                            let versionAddr = funcs.il2cpp_version;
                            if (typeof versionAddr === 'number') {
                                versionAddr = ptr(versionAddr);
                            }
                            
                            const VersionFunc = new NativeFunction(versionAddr, "pointer", [], 'win64');
                            const versionPtr = VersionFunc();
                            if (versionPtr && !versionPtr.isNull()) {
                                version = versionPtr.readUtf8String();
                            }
                        } catch (e) {
                            console.log("[WARN] Could not get IL2CPP version: " + e.toString());
                        }
                    }
                    
                    const result = {
                        version: version,
                        domain: ptr(domain).toString(),
                        gameAssembly: {
                            name: gameAssembly.name,
                            base: gameAssembly.base.toString(),
                            size: gameAssembly.size
                        },
                        assemblies: []
                    };
                    
                    // Get assemblies
                    if (funcs.il2cpp_domain_get_assemblies) {
                        // Ensure pointer is valid
                        let assembliesAddr = funcs.il2cpp_domain_get_assemblies;
                        if (typeof assembliesAddr === 'number') {
                            assembliesAddr = ptr(assembliesAddr);
                        }
                        
                        const GetAssemblies = new NativeFunction(
                            assembliesAddr,
                            "pointer", // Il2CppAssembly**
                            ["pointer", "pointer"], // domain, size
                            'win64'  // Explicit calling convention for Windows x64
                        );
                        
                        const sizePtr = Memory.alloc(Process.pointerSize);
                        const assembliesPtr = GetAssemblies(domain, sizePtr);
                        const size = sizePtr.readUInt();
                        
                        console.log("[SUCCESS] Found " + size + " assemblies");
                        
                        if (assembliesPtr && !assembliesPtr.isNull() && size > 0) {
                            // Read assembly pointers array
                                    for (let i = 0; i < Math.min(size, 50); i++) { // Reduced limit to avoid timeout
                                try {
                                    const assemblyPtr = assembliesPtr.add(i * Process.pointerSize).readPointer();
                                    if (assemblyPtr && !assemblyPtr.isNull()) {
                                    // Get assembly image
                                    if (funcs.il2cpp_assembly_get_image) {
                                        let imageAddr = funcs.il2cpp_assembly_get_image;
                                        if (typeof imageAddr === 'number') {
                                            imageAddr = ptr(imageAddr);
                                        }
                                        
                                        const GetImage = new NativeFunction(
                                            imageAddr,
                                            Il2CppImage,
                                            [Il2CppAssembly],
                                            'win64'
                                        );
                                            
                                            const image = GetImage(assemblyPtr);
                                            if (image && !image.isNull()) {
                                            // Get image name
                                            let imageName = "unknown";
                                            if (funcs.il2cpp_image_get_name) {
                                                let nameAddr = funcs.il2cpp_image_get_name;
                                                if (typeof nameAddr === 'number') {
                                                    nameAddr = ptr(nameAddr);
                                                }
                                                
                                                const GetImageName = new NativeFunction(
                                                    nameAddr,
                                                    "pointer",
                                                    [Il2CppImage],
                                                    'win64'
                                                );
                                                    const namePtr = GetImageName(image);
                                                    if (namePtr && !namePtr.isNull()) {
                                                        imageName = namePtr.readUtf8String();
                                                    }
                                                }
                                                
                                                const assemblyInfo = {
                                                    name: imageName,
                                                    image: imageName,
                                                    classes: []
                                                };
                                                
                                                // Get classes from image
                                                // Try multiple methods since il2cpp_image_get_classes might not be exported
                                                
                                                // Method 1: Use il2cpp_image_get_class_count + il2cpp_image_get_class (if available)
                                                if (funcs.il2cpp_image_get_class_count) {
                                                    let countAddr = funcs.il2cpp_image_get_class_count;
                                                    if (typeof countAddr === 'number') {
                                                        countAddr = ptr(countAddr);
                                                    }
                                                    
                                                    const GetClassCount = new NativeFunction(
                                                        countAddr,
                                                        "uint32",
                                                        [Il2CppImage],
                                                        'win64'
                                                    );
                                                    
                                                    const classCount = GetClassCount(image);
                                                    console.log("[INFO] Image " + imageName + " has " + classCount + " classes");
                                                    
                                                    if (classCount > 0 && classCount < 10000) { // Reasonable limit
                                                        // Try Method 1a: il2cpp_image_get_classes (if available)
                                                        if (funcs.il2cpp_image_get_classes) {
                                                            let classesAddr = funcs.il2cpp_image_get_classes;
                                                            if (typeof classesAddr === 'number') {
                                                                classesAddr = ptr(classesAddr);
                                                            }
                                                            
                                                            const GetClasses = new NativeFunction(
                                                                classesAddr,
                                                                "pointer", // Il2CppClass**
                                                                [Il2CppImage, "pointer"], // image, size
                                                                'win64'
                                                            );
                                                            
                                                            const classSizePtr = Memory.alloc(Process.pointerSize);
                                                            const classesPtr = GetClasses(image, classSizePtr);
                                                            const actualClassCount = classSizePtr.readUInt();
                                                            
                                                            for (let j = 0; j < Math.min(actualClassCount, 1000); j++) {
                                                            try {
                                                                const classPtr = classesPtr.add(j * Process.pointerSize).readPointer();
                                                                if (classPtr && !classPtr.isNull()) {
                                                                    // Get class name
                                                                    let className = "unknown";
                                                                    if (funcs.il2cpp_class_get_name) {
                                                                        let classNameAddr = funcs.il2cpp_class_get_name;
                                                                        if (typeof classNameAddr === 'number') {
                                                                            classNameAddr = ptr(classNameAddr);
                                                                        }
                                                                        
                                                                        const GetClassName = new NativeFunction(
                                                                            classNameAddr,
                                                                            "pointer",
                                                                            [Il2CppClass],
                                                                            'win64'
                                                                        );
                                                                        const namePtr = GetClassName(classPtr);
                                                                        if (namePtr && !namePtr.isNull()) {
                                                                            className = namePtr.readUtf8String();
                                                                        }
                                                                    }
                                                                    
                                                                    // Get namespace
                                                                    let namespace = "";
                                                                    if (funcs.il2cpp_class_get_namespace) {
                                                                        let nsAddr = funcs.il2cpp_class_get_namespace;
                                                                        if (typeof nsAddr === 'number') {
                                                                            nsAddr = ptr(nsAddr);
                                                                        }
                                                                        
                                                                        const GetNamespace = new NativeFunction(
                                                                            nsAddr,
                                                                            "pointer",
                                                                            [Il2CppClass],
                                                                            'win64'
                                                                        );
                                                                        const nsPtr = GetNamespace(classPtr);
                                                                        if (nsPtr && !nsPtr.isNull()) {
                                                                            namespace = nsPtr.readUtf8String();
                                                                        }
                                                                    }
                                                                    
                                                                    // Check if class name looks obfuscated
                                                                    const isObfuscated = className.length <= 4 && 
                                                                        !className.match(/^[A-Z][a-z]/) && 
                                                                        className !== "<Module>" &&
                                                                        className !== "MonoScriptData";
                                                                    
                                                                    // Check if in Protocol assembly
                                                                    const isProtocolAssembly = imageName.includes("Protocol") || 
                                                                        imageName.includes("protocol");
                                                                    
                                                                    const classInfo = {
                                                                        name: className,
                                                                        namespace: namespace,
                                                                        methods: [],
                                                                        isObfuscated: isObfuscated,
                                                                        isProtocolAssembly: isProtocolAssembly,
                                                                        interfaces: [],
                                                                        fields: [],
                                                                        properties: [],
                                                                        constants: [],
                                                                        fieldNumbers: {}
                                                                    };
                                                                    
                                                                    // Try to get interfaces (to identify IMessage implementations)
                                                                    if (funcs.il2cpp_class_get_interfaces) {
                                                                        let interfacesAddr = funcs.il2cpp_class_get_interfaces;
                                                                        if (typeof interfacesAddr === 'number') {
                                                                            interfacesAddr = ptr(interfacesAddr);
                                                                        }
                                                                        
                                                                        try {
                                                                            const GetInterfaces = new NativeFunction(
                                                                                interfacesAddr,
                                                                                "pointer",
                                                                                [Il2CppClass, "pointer"],
                                                                                'win64'
                                                                            );
                                                                            
                                                                            const interfaceSizePtr = Memory.alloc(Process.pointerSize);
                                                                            const interfacesPtr = GetInterfaces(classPtr, interfaceSizePtr);
                                                                            if (interfacesPtr && !interfacesPtr.isNull()) {
                                                                                const interfaceCount = interfaceSizePtr.readUInt();
                                                                                for (let k = 0; k < Math.min(interfaceCount, 20); k++) {
                                                                                    try {
                                                                                        const interfacePtr = interfacesPtr.add(k * Process.pointerSize).readPointer();
                                                                                        if (interfacePtr && !interfacePtr.isNull()) {
                                                                                            if (funcs.il2cpp_class_get_name) {
                                                                                                let interfaceNameAddr = funcs.il2cpp_class_get_name;
                                                                                                if (typeof interfaceNameAddr === 'number') {
                                                                                                    interfaceNameAddr = ptr(interfaceNameAddr);
                                                                                                }
                                                                                                
                                                                                                const GetInterfaceName = new NativeFunction(
                                                                                                    interfaceNameAddr,
                                                                                                    "pointer",
                                                                                                    [Il2CppClass],
                                                                                                    'win64'
                                                                                                );
                                                                                                const namePtr = GetInterfaceName(interfacePtr);
                                                                                                if (namePtr && !namePtr.isNull()) {
                                                                                                    const interfaceName = namePtr.readUtf8String();
                                                                                                    classInfo.interfaces.push(interfaceName);
                                                                                                    
                                                                                                    if (interfaceName.includes("IMessage") || interfaceName.includes("Google.Protobuf")) {
                                                                                                        classInfo.isProtobufMessage = true;
                                                                                                    }
                                                                                                }
                                                                                            }
                                                                                        }
                                                                                    } catch (e) {
                                                                                        // Skip this interface
                                                                                    }
                                                                                }
                                                                            }
                                                                        } catch (e) {
                                                                            // Could not get interfaces
                                                                        }
                                                                    }
                                                                    
                                                                    // Try to get fields
                                                                    if (funcs.il2cpp_class_get_fields && funcs.il2cpp_class_get_field_count) {
                                                                        let fieldCountAddr = funcs.il2cpp_class_get_field_count;
                                                                        if (typeof fieldCountAddr === 'number') {
                                                                            fieldCountAddr = ptr(fieldCountAddr);
                                                                        }
                                                                        
                                                                        try {
                                                                            const GetFieldCount = new NativeFunction(
                                                                                fieldCountAddr,
                                                                                "uint32",
                                                                                [Il2CppClass],
                                                                                'win64'
                                                                            );
                                                                            
                                                                            const fieldCount = GetFieldCount(classPtr);
                                                                            if (fieldCount > 0 && fieldCount < 200) { // Reduced limit
                                                                                let fieldsAddr = funcs.il2cpp_class_get_fields;
                                                                                if (typeof fieldsAddr === 'number') {
                                                                                    fieldsAddr = ptr(fieldsAddr);
                                                                                }
                                                                                
                                                                                const GetFields = new NativeFunction(
                                                                                    fieldsAddr,
                                                                                    "pointer",
                                                                                    [Il2CppClass, "pointer"],
                                                                                    'win64'
                                                                                );
                                                                                
                                                                                const fieldSizePtr = Memory.alloc(Process.pointerSize);
                                                                                const fieldsPtr = GetFields(classPtr, fieldSizePtr);
                                                                                if (fieldsPtr && !fieldsPtr.isNull()) {
                                                                                    const actualFieldCount = fieldSizePtr.readUInt();
                                                                                    for (let k = 0; k < Math.min(actualFieldCount, 30); k++) {
                                                                                        try {
                                                                                            const fieldPtr = fieldsPtr.add(k * Process.pointerSize).readPointer();
                                                                                            if (fieldPtr && !fieldPtr.isNull()) {
                                                                                                // Try to get field name and type
                                                                                                let fieldName = "field_" + k;
                                                                                                let fieldType = "unknown";
                                                                                                
                                                                                                // Try to get field name
                                                                                                if (funcs.il2cpp_field_get_name) {
                                                                                                    let fieldNameAddr = funcs.il2cpp_field_get_name;
                                                                                                    if (typeof fieldNameAddr === 'number') {
                                                                                                        fieldNameAddr = ptr(fieldNameAddr);
                                                                                                    }
                                                                                                    
                                                                                                    const GetFieldName = new NativeFunction(
                                                                                                        fieldNameAddr,
                                                                                                        "pointer",
                                                                                                        ["pointer"], // Il2CppField
                                                                                                        'win64'
                                                                                                    );
                                                                                                    const namePtr = GetFieldName(fieldPtr);
                                                                                                    if (namePtr && !namePtr.isNull()) {
                                                                                                        fieldName = namePtr.readUtf8String();
                                                                                                    }
                                                                                                }
                                                                                                
                                                                                                // Try to get field type
                                                                                                let typePtr = null;
                                                                                                if (funcs.il2cpp_field_get_type && funcs.il2cpp_type_get_name) {
                                                                                                    try {
                                                                                                        let fieldTypeAddr = funcs.il2cpp_field_get_type;
                                                                                                        if (typeof fieldTypeAddr === 'number') {
                                                                                                            fieldTypeAddr = ptr(fieldTypeAddr);
                                                                                                        }
                                                                                                        
                                                                                                        const GetFieldType = new NativeFunction(
                                                                                                            fieldTypeAddr,
                                                                                                            "pointer", // Il2CppType*
                                                                                                            ["pointer"], // Il2CppField
                                                                                                            'win64'
                                                                                                        );
                                                                                                        typePtr = GetFieldType(fieldPtr);
                                                                                                        
                                                                                                        if (typePtr && !typePtr.isNull()) {
                                                                                                            let typeNameAddr = funcs.il2cpp_type_get_name;
                                                                                                            if (typeof typeNameAddr === 'number') {
                                                                                                                typeNameAddr = ptr(typeNameAddr);
                                                                                                            }
                                                                                                            
                                                                                                            const GetTypeName = new NativeFunction(
                                                                                                                typeNameAddr,
                                                                                                                "pointer",
                                                                                                                ["pointer"], // Il2CppType*
                                                                                                                'win64'
                                                                                                            );
                                                                                                            const typeNamePtr = GetTypeName(typePtr);
                                                                                                            if (typeNamePtr && !typeNamePtr.isNull()) {
                                                                                                                fieldType = typeNamePtr.readUtf8String();
                                                                                                            }
                                                                                                        }
                                                                                                    } catch (e) {
                                                                                                        // Could not get field type
                                                                                                    }
                                                                                                }
                                                                                                
                                                                                                // Try to get field flags to detect constants
                                                                                                let fieldFlags = 0;
                                                                                                let isConstant = false;
                                                                                                let constantValue = null;
                                                                                                
                                                                                                if (funcs.il2cpp_field_get_flags) {
                                                                                                    try {
                                                                                                        let fieldFlagsAddr = funcs.il2cpp_field_get_flags;
                                                                                                        if (typeof fieldFlagsAddr === 'number') {
                                                                                                            fieldFlagsAddr = ptr(fieldFlagsAddr);
                                                                                                        }
                                                                                                        
                                                                                                        const GetFieldFlags = new NativeFunction(
                                                                                                            fieldFlagsAddr,
                                                                                                            "uint32", // FieldAttributes enum
                                                                                                            ["pointer"], // Il2CppField
                                                                                                            'win64'
                                                                                                        );
                                                                                                        fieldFlags = GetFieldFlags(fieldPtr);
                                                                                                        
                                                                                                        // Check if field is static and literal (constant)
                                                                                                        // FIELD_ATTRIBUTE_STATIC = 0x0010 (16)
                                                                                                        // FIELD_ATTRIBUTE_LITERAL = 0x0040 (64)
                                                                                                        // FIELD_ATTRIBUTE_HAS_DEFAULT = 0x8000 (32768)
                                                                                                        const FIELD_ATTRIBUTE_STATIC = 0x0010;
                                                                                                        const FIELD_ATTRIBUTE_LITERAL = 0x0040;
                                                                                                        
                                                                                                        if ((fieldFlags & FIELD_ATTRIBUTE_STATIC) && (fieldFlags & FIELD_ATTRIBUTE_LITERAL)) {
                                                                                                            isConstant = true;
                                                                                                            
                                                                                                            // Check if type is int/int32
                                                                                                            if (fieldType === "Int32" || fieldType === "int" || fieldType === "System.Int32") {
                                                                                                                // Try to read constant value (simplified - skip for now to avoid timeout)
                                                                                                                // TODO: Re-enable after optimizing script load time
                                                                                                                // if (funcs.il2cpp_field_static_get_value) {
                                                                                                                //     try {
                                                                                                                //         let staticGetValueAddr = funcs.il2cpp_field_static_get_value;
                                                                                                                //         if (typeof staticGetValueAddr === 'number') {
                                                                                                                //             staticGetValueAddr = ptr(staticGetValueAddr);
                                                                                                                //         }
                                                                                                                //         
                                                                                                                //         const GetStaticValue = new NativeFunction(
                                                                                                                //             staticGetValueAddr,
                                                                                                                //             "void",
                                                                                                                //             ["pointer", "pointer"],
                                                                                                                //             'win64'
                                                                                                                //         );
                                                                                                                //         
                                                                                                                //         const valueBuffer = Memory.alloc(4);
                                                                                                                //         GetStaticValue(fieldPtr, valueBuffer);
                                                                                                                //         constantValue = valueBuffer.readInt32();
                                                                                                                //     } catch (e) {
                                                                                                                //         // Skip constant value reading
                                                                                                                //     }
                                                                                                                // }
                                                                                                            }
                                                                                                        }
                                                                                                    } catch (e) {
                                                                                                        // Could not get field flags
                                                                                                    }
                                                                                                }
                                                                                                
                                                                                                classInfo.fields.push({
                                                                                                    name: fieldName,
                                                                                                    type: fieldType,
                                                                                                    address: fieldPtr.toString(),
                                                                                                    flags: fieldFlags,
                                                                                                    isConstant: isConstant
                                                                                                });
                                                                                                
                                                                                                // Store constant metadata (value will be extracted in post-processing)
                                                                                                if (isConstant) {
                                                                                                    classInfo.constants.push({
                                                                                                        name: fieldName,
                                                                                                        value: null, // Will be extracted later to avoid timeout
                                                                                                        type: fieldType,
                                                                                                        address: fieldPtr.toString()
                                                                                                    });
                                                                                                    // Don't store in fieldNumbers yet - value not available
                                                                                                }
                                                                                            }
                                                                                        } catch (e) {
                                                                                            // Skip this field
                                                                                        }
                                                                                    }
                                                                                }
                                                                            }
                                                                        } catch (e) {
                                                                            // Could not get fields
                                                                        }
                                                                    }
                                                                    
                                                                    // Get methods
                                                                    if (funcs.il2cpp_class_get_methods && funcs.il2cpp_class_get_method_count) {
                                                                        let methodCountAddr = funcs.il2cpp_class_get_method_count;
                                                                        if (typeof methodCountAddr === 'number') {
                                                                            methodCountAddr = ptr(methodCountAddr);
                                                                        }
                                                                        
                                                                        const GetMethodCount = new NativeFunction(
                                                                            methodCountAddr,
                                                                            "uint32",
                                                                            [Il2CppClass],
                                                                            'win64'
                                                                        );
                                                                        
                                                                        const methodCount = GetMethodCount(classPtr);
                                                                        
                                                                        if (methodCount > 0 && methodCount < 1000) {
                                                                            let methodsAddr = funcs.il2cpp_class_get_methods;
                                                                            if (typeof methodsAddr === 'number') {
                                                                                methodsAddr = ptr(methodsAddr);
                                                                            }
                                                                            
                                                                            const GetMethods = new NativeFunction(
                                                                                methodsAddr,
                                                                                "pointer",
                                                                                [Il2CppClass, "pointer"],
                                                                                'win64'
                                                                            );
                                                                            
                                                                            const methodSizePtr = Memory.alloc(Process.pointerSize);
                                                                            const methodsPtr = GetMethods(classPtr, methodSizePtr);
                                                                            const actualMethodCount = methodSizePtr.readUInt();
                                                                            
                                                                            // First pass: collect all methods with their return types
                                                                            const methodsList = [];
                                                                            // Reduce limit to avoid timeout during script loading
                                                                            for (let k = 0; k < Math.min(actualMethodCount, 50); k++) {
                                                                                try {
                                                                                    const methodPtr = methodsPtr.add(k * Process.pointerSize).readPointer();
                                                                                    if (methodPtr && !methodPtr.isNull()) {
                                                                                        let methodName = "unknown";
                                                                                        let returnType = "unknown";
                                                                                        
                                                                                        // Get method name
                                                                                        if (funcs.il2cpp_method_get_name) {
                                                                                            let methodNameAddr = funcs.il2cpp_method_get_name;
                                                                                            if (typeof methodNameAddr === 'number') {
                                                                                                methodNameAddr = ptr(methodNameAddr);
                                                                                            }
                                                                                            
                                                                                            const GetMethodName = new NativeFunction(
                                                                                                methodNameAddr,
                                                                                                "pointer",
                                                                                                [Il2CppMethod],
                                                                                                'win64'
                                                                                            );
                                                                                            const namePtr = GetMethodName(methodPtr);
                                                                                            if (namePtr && !namePtr.isNull()) {
                                                                                                methodName = namePtr.readUtf8String();
                                                                                            }
                                                                                        }
                                                                                        
                                                                                        // Get return type (for property detection)
                                                                                        if (funcs.il2cpp_method_get_return_type && funcs.il2cpp_type_get_name) {
                                                                                            try {
                                                                                                let returnTypeAddr = funcs.il2cpp_method_get_return_type;
                                                                                                if (typeof returnTypeAddr === 'number') {
                                                                                                    returnTypeAddr = ptr(returnTypeAddr);
                                                                                                }
                                                                                                
                                                                                                const GetReturnType = new NativeFunction(
                                                                                                    returnTypeAddr,
                                                                                                    "pointer", // Il2CppType*
                                                                                                    [Il2CppMethod],
                                                                                                    'win64'
                                                                                                );
                                                                                                const typePtr = GetReturnType(methodPtr);
                                                                                                if (typePtr && !typePtr.isNull()) {
                                                                                                    let typeNameAddr = funcs.il2cpp_type_get_name;
                                                                                                    if (typeof typeNameAddr === 'number') {
                                                                                                        typeNameAddr = ptr(typeNameAddr);
                                                                                                    }
                                                                                                    
                                                                                                    const GetTypeName = new NativeFunction(
                                                                                                        typeNameAddr,
                                                                                                        "pointer",
                                                                                                        ["pointer"], // Il2CppType*
                                                                                                        'win64'
                                                                                                    );
                                                                                                    const typeNamePtr = GetTypeName(typePtr);
                                                                                                    if (typeNamePtr && !typeNamePtr.isNull()) {
                                                                                                        returnType = typeNamePtr.readUtf8String();
                                                                                                    }
                                                                                                }
                                                                                            } catch (e) {
                                                                                                // Could not get return type
                                                                                            }
                                                                                        }
                                                                                        
                                                                                        methodsList.push({
                                                                                            name: methodName,
                                                                                            returnType: returnType,
                                                                                            address: methodPtr.toString(),
                                                                                            methodPtr: methodPtr
                                                                                        });
                                                                                    }
                                                                                } catch (e) {
                                                                                    // Skip this method
                                                                                }
                                                                            }
                                                                            
                                                                            // Second pass: identify properties from get_/set_ methods
                                                                            const propertyMap = {};
                                                                            for (const method of methodsList) {
                                                                                const methodName = method.name;
                                                                                
                                                                                // Check if it's a getter or setter
                                                                                if (methodName.startsWith("get_")) {
                                                                                    const propName = methodName.substring(4); // Remove "get_"
                                                                                    if (!propertyMap[propName]) {
                                                                                        propertyMap[propName] = {
                                                                                            name: propName,
                                                                                            getter: methodName,
                                                                                            setter: null,
                                                                                            type: method.returnType,
                                                                                            getterAddress: method.address
                                                                                        };
                                                                                    } else {
                                                                                        propertyMap[propName].getter = methodName;
                                                                                        propertyMap[propName].type = method.returnType;
                                                                                        propertyMap[propName].getterAddress = method.address;
                                                                                    }
                                                                                } else if (methodName.startsWith("set_")) {
                                                                                    const propName = methodName.substring(4); // Remove "set_"
                                                                                    if (!propertyMap[propName]) {
                                                                                        propertyMap[propName] = {
                                                                                            name: propName,
                                                                                            getter: null,
                                                                                            setter: methodName,
                                                                                            type: "unknown",
                                                                                            setterAddress: method.address
                                                                                        };
                                                                                    } else {
                                                                                        propertyMap[propName].setter = methodName;
                                                                                        propertyMap[propName].setterAddress = method.address;
                                                                                    }
                                                                                }
                                                                            }
                                                                            
                                                                            // Add properties to classInfo
                                                                            for (const propName in propertyMap) {
                                                                                const prop = propertyMap[propName];
                                                                                // Only add if it has at least a getter (properties can be read-only)
                                                                                if (prop.getter) {
                                                                                    classInfo.properties.push({
                                                                                        name: prop.name,
                                                                                        type: prop.type,
                                                                                        getter: prop.getter,
                                                                                        setter: prop.setter || null,
                                                                                        getterAddress: prop.getterAddress,
                                                                                        setterAddress: prop.setterAddress || null,
                                                                                        fieldNumber: null // Will be filled when extracting constants
                                                                                    });
                                                                                }
                                                                            }
                                                                            
                                                                            // Add all methods to classInfo (including getters/setters)
                                                                            for (const method of methodsList) {
                                                                                classInfo.methods.push({
                                                                                    name: method.name,
                                                                                    address: method.address,
                                                                                    returnType: method.returnType
                                                                                });
                                                                            }
                                                                        }
                                                                    }
                                                                    
                                                                    assemblyInfo.classes.push(classInfo);
                                                                }
                                                            } catch (e) {
                                                                // Skip this class
                                                            }
                                                        }
                                                        } else {
                                                            // Method 1b: Use il2cpp_image_get_class (singular) to get classes one by one
                                                            console.log("[INFO] il2cpp_image_get_classes not found, trying il2cpp_image_get_class...");
                                                            if (funcs.il2cpp_image_get_class) {
                                                                let getClassAddr = funcs.il2cpp_image_get_class;
                                                                if (typeof getClassAddr === 'number') {
                                                                    getClassAddr = ptr(getClassAddr);
                                                                }
                                                                
                                                                const GetClass = new NativeFunction(
                                                                    getClassAddr,
                                                                    Il2CppClass,
                                                                    [Il2CppImage, "uint32"], // image, index
                                                                    'win64'
                                                                );
                                                                
                                                                for (let j = 0; j < Math.min(classCount, 500); j++) { // Reduced to avoid timeout
                                                                    try {
                                                                        const classPtr = GetClass(image, j);
                                                                        if (classPtr && !classPtr.isNull()) {
                                                                            // Get class info (same code as above)
                                                                            let className = "unknown";
                                                                            if (funcs.il2cpp_class_get_name) {
                                                                                let classNameAddr = funcs.il2cpp_class_get_name;
                                                                                if (typeof classNameAddr === 'number') {
                                                                                    classNameAddr = ptr(classNameAddr);
                                                                                }
                                                                                
                                                                                const GetClassName = new NativeFunction(
                                                                                    classNameAddr,
                                                                                    "pointer",
                                                                                    [Il2CppClass],
                                                                                    'win64'
                                                                                );
                                                                                const namePtr = GetClassName(classPtr);
                                                                                if (namePtr && !namePtr.isNull()) {
                                                                                    className = namePtr.readUtf8String();
                                                                                }
                                                                            }
                                                                            
                                                                            let namespace = "";
                                                                            if (funcs.il2cpp_class_get_namespace) {
                                                                                let nsAddr = funcs.il2cpp_class_get_namespace;
                                                                                if (typeof nsAddr === 'number') {
                                                                                    nsAddr = ptr(nsAddr);
                                                                                }
                                                                                
                                                                                const GetNamespace = new NativeFunction(
                                                                                    nsAddr,
                                                                                    "pointer",
                                                                                    [Il2CppClass],
                                                                                    'win64'
                                                                                );
                                                                                const nsPtr = GetNamespace(classPtr);
                                                                                if (nsPtr && !nsPtr.isNull()) {
                                                                                    namespace = nsPtr.readUtf8String();
                                                                                }
                                                                            }
                                                                            
                                                                            // Check if class name looks obfuscated (short name, no meaningful words)
                                                                            const isObfuscated = className.length <= 4 && 
                                                                                !className.match(/^[A-Z][a-z]/) && 
                                                                                className !== "<Module>" &&
                                                                                className !== "MonoScriptData";
                                                                            
                                                                            // Check if in Protocol assembly (likely protobuf message)
                                                                            const isProtocolAssembly = imageName.includes("Protocol") || 
                                                                                imageName.includes("protocol");
                                                                            
                                                                            const classInfo = {
                                                                                name: className,
                                                                                namespace: namespace,
                                                                                methods: [],
                                                                                isObfuscated: isObfuscated,
                                                                                isProtocolAssembly: isProtocolAssembly,
                                                                                interfaces: [],
                                                                                fields: [],
                                                                                properties: [],
                                                                                constants: [],
                                                                                fieldNumbers: {}
                                                                            };
                                                                            
                                                                            // Try to get interfaces (to identify IMessage implementations)
                                                                            if (funcs.il2cpp_class_get_interfaces) {
                                                                                let interfacesAddr = funcs.il2cpp_class_get_interfaces;
                                                                                if (typeof interfacesAddr === 'number') {
                                                                                    interfacesAddr = ptr(interfacesAddr);
                                                                                }
                                                                                
                                                                                try {
                                                                                    const GetInterfaces = new NativeFunction(
                                                                                        interfacesAddr,
                                                                                        "pointer",
                                                                                        [Il2CppClass, "pointer"],
                                                                                        'win64'
                                                                                    );
                                                                                    
                                                                                    const interfaceSizePtr = Memory.alloc(Process.pointerSize);
                                                                                    const interfacesPtr = GetInterfaces(classPtr, interfaceSizePtr);
                                                                                    if (interfacesPtr && !interfacesPtr.isNull()) {
                                                                                        const interfaceCount = interfaceSizePtr.readUInt();
                                                                                        for (let k = 0; k < Math.min(interfaceCount, 20); k++) {
                                                                                            try {
                                                                                                const interfacePtr = interfacesPtr.add(k * Process.pointerSize).readPointer();
                                                                                                if (interfacePtr && !interfacePtr.isNull()) {
                                                                                                    // Get interface name
                                                                                                    if (funcs.il2cpp_class_get_name) {
                                                                                                        let interfaceNameAddr = funcs.il2cpp_class_get_name;
                                                                                                        if (typeof interfaceNameAddr === 'number') {
                                                                                                            interfaceNameAddr = ptr(interfaceNameAddr);
                                                                                                        }
                                                                                                        
                                                                                                        const GetInterfaceName = new NativeFunction(
                                                                                                            interfaceNameAddr,
                                                                                                            "pointer",
                                                                                                            [Il2CppClass],
                                                                                                            'win64'
                                                                                                        );
                                                                                                        const namePtr = GetInterfaceName(interfacePtr);
                                                                                                        if (namePtr && !namePtr.isNull()) {
                                                                                                            const interfaceName = namePtr.readUtf8String();
                                                                                                            classInfo.interfaces.push(interfaceName);
                                                                                                            
                                                                                                            // Check if it implements IMessage (protobuf message)
                                                                                                            if (interfaceName.includes("IMessage") || interfaceName.includes("Google.Protobuf")) {
                                                                                                                classInfo.isProtobufMessage = true;
                                                                                                            }
                                                                                                        }
                                                                                                    }
                                                                                                }
                                                                                            } catch (e) {
                                                                                                // Skip this interface
                                                                                            }
                                                                                        }
                                                                                    }
                                                                                } catch (e) {
                                                                                    // Could not get interfaces
                                                                                }
                                                                            }
                                                                            
                                                                            // Try to get fields/properties (protobuf messages have properties)
                                                                            if (funcs.il2cpp_class_get_fields && funcs.il2cpp_class_get_field_count) {
                                                                                let fieldCountAddr = funcs.il2cpp_class_get_field_count;
                                                                                if (typeof fieldCountAddr === 'number') {
                                                                                    fieldCountAddr = ptr(fieldCountAddr);
                                                                                }
                                                                                
                                                                                try {
                                                                                    const GetFieldCount = new NativeFunction(
                                                                                        fieldCountAddr,
                                                                                        "uint32",
                                                                                        [Il2CppClass],
                                                                                        'win64'
                                                                                    );
                                                                                    
                                                                                    const fieldCount = GetFieldCount(classPtr);
                                                                                    if (fieldCount > 0 && fieldCount < 500) { // Reasonable limit
                                                                                        let fieldsAddr = funcs.il2cpp_class_get_fields;
                                                                                        if (typeof fieldsAddr === 'number') {
                                                                                            fieldsAddr = ptr(fieldsAddr);
                                                                                        }
                                                                                        
                                                                                        const GetFields = new NativeFunction(
                                                                                            fieldsAddr,
                                                                                            "pointer",
                                                                                            [Il2CppClass, "pointer"],
                                                                                            'win64'
                                                                                        );
                                                                                        
                                                                                        const fieldSizePtr = Memory.alloc(Process.pointerSize);
                                                                                        const fieldsPtr = GetFields(classPtr, fieldSizePtr);
                                                                                        if (fieldsPtr && !fieldsPtr.isNull()) {
                                                                                            const actualFieldCount = fieldSizePtr.readUInt();
                                                                                            for (let k = 0; k < Math.min(actualFieldCount, 30); k++) {
                                                                                                try {
                                                                                                    const fieldPtr = fieldsPtr.add(k * Process.pointerSize).readPointer();
                                                                                                    if (fieldPtr && !fieldPtr.isNull()) {
                                                                                                        // Try to get field name and type
                                                                                                        let fieldName = "field_" + k;
                                                                                                        let fieldType = "unknown";
                                                                                                        
                                                                                                        // Try to get field name
                                                                                                        if (funcs.il2cpp_field_get_name) {
                                                                                                            let fieldNameAddr = funcs.il2cpp_field_get_name;
                                                                                                            if (typeof fieldNameAddr === 'number') {
                                                                                                                fieldNameAddr = ptr(fieldNameAddr);
                                                                                                            }
                                                                                                            
                                                                                                            const GetFieldName = new NativeFunction(
                                                                                                                fieldNameAddr,
                                                                                                                "pointer",
                                                                                                                ["pointer"], // Il2CppField
                                                                                                                'win64'
                                                                                                            );
                                                                                                            const namePtr = GetFieldName(fieldPtr);
                                                                                                            if (namePtr && !namePtr.isNull()) {
                                                                                                                fieldName = namePtr.readUtf8String();
                                                                                                            }
                                                                                                        }
                                                                                                        
                                                                                                        // Try to get field type
                                                                                                        let typePtr = null;
                                                                                                        if (funcs.il2cpp_field_get_type && funcs.il2cpp_type_get_name) {
                                                                                                            try {
                                                                                                                let fieldTypeAddr = funcs.il2cpp_field_get_type;
                                                                                                                if (typeof fieldTypeAddr === 'number') {
                                                                                                                    fieldTypeAddr = ptr(fieldTypeAddr);
                                                                                                                }
                                                                                                                
                                                                                                                const GetFieldType = new NativeFunction(
                                                                                                                    fieldTypeAddr,
                                                                                                                    "pointer", // Il2CppType*
                                                                                                                    ["pointer"], // Il2CppField
                                                                                                                    'win64'
                                                                                                                );
                                                                                                                typePtr = GetFieldType(fieldPtr);
                                                                                                                
                                                                                                                if (typePtr && !typePtr.isNull()) {
                                                                                                                    let typeNameAddr = funcs.il2cpp_type_get_name;
                                                                                                                    if (typeof typeNameAddr === 'number') {
                                                                                                                        typeNameAddr = ptr(typeNameAddr);
                                                                                                                    }
                                                                                                                    
                                                                                                                    const GetTypeName = new NativeFunction(
                                                                                                                        typeNameAddr,
                                                                                                                        "pointer",
                                                                                                                        ["pointer"], // Il2CppType*
                                                                                                                        'win64'
                                                                                                                    );
                                                                                                                    const typeNamePtr = GetTypeName(typePtr);
                                                                                                                    if (typeNamePtr && !typeNamePtr.isNull()) {
                                                                                                                        fieldType = typeNamePtr.readUtf8String();
                                                                                                                    }
                                                                                                                }
                                                                                                            } catch (e) {
                                                                                                                // Could not get field type
                                                                                                            }
                                                                                                        }
                                                                                                        
                                                                                                        // Try to get field flags to detect constants
                                                                                                        let fieldFlags = 0;
                                                                                                        let isConstant = false;
                                                                                                        let constantValue = null;
                                                                                                        
                                                                                                        if (funcs.il2cpp_field_get_flags) {
                                                                                                            try {
                                                                                                                let fieldFlagsAddr = funcs.il2cpp_field_get_flags;
                                                                                                                if (typeof fieldFlagsAddr === 'number') {
                                                                                                                    fieldFlagsAddr = ptr(fieldFlagsAddr);
                                                                                                                }
                                                                                                                
                                                                                                                const GetFieldFlags = new NativeFunction(
                                                                                                                    fieldFlagsAddr,
                                                                                                                    "uint32", // FieldAttributes enum
                                                                                                                    ["pointer"], // Il2CppField
                                                                                                                    'win64'
                                                                                                                );
                                                                                                                fieldFlags = GetFieldFlags(fieldPtr);
                                                                                                                
                                                                                                                // Check if field is static and literal (constant)
                                                                                                                // FIELD_ATTRIBUTE_STATIC = 0x0010 (16)
                                                                                                                // FIELD_ATTRIBUTE_LITERAL = 0x0040 (64)
                                                                                                                const FIELD_ATTRIBUTE_STATIC = 0x0010;
                                                                                                                const FIELD_ATTRIBUTE_LITERAL = 0x0040;
                                                                                                                
                                                                                                                if ((fieldFlags & FIELD_ATTRIBUTE_STATIC) && (fieldFlags & FIELD_ATTRIBUTE_LITERAL)) {
                                                                                                                    isConstant = true;
                                                                                                                    
                                                                                                                    // Check if type is int/int32
                                                                                                                    if (fieldType === "Int32" || fieldType === "int" || fieldType === "System.Int32") {
                                                                                                                        // Try to read constant value
                                                                                                                        if (funcs.il2cpp_field_static_get_value) {
                                                                                                                            try {
                                                                                                                                let staticGetValueAddr = funcs.il2cpp_field_static_get_value;
                                                                                                                                if (typeof staticGetValueAddr === 'number') {
                                                                                                                                    staticGetValueAddr = ptr(staticGetValueAddr);
                                                                                                                                }
                                                                                                                                
                                                                                                                                // il2cpp_field_static_get_value(Il2CppField* field, Il2CppObject** value)
                                                                                                                                const GetStaticValue = new NativeFunction(
                                                                                                                                    staticGetValueAddr,
                                                                                                                                    "void",
                                                                                                                                    ["pointer", "pointer"], // Il2CppField*, void* (output buffer)
                                                                                                                                    'win64'
                                                                                                                                );
                                                                                                                                
                                                                                                                                // Allocate buffer for int value
                                                                                                                                const valueBuffer = Memory.alloc(4); // 4 bytes for int32
                                                                                                                                GetStaticValue(fieldPtr, valueBuffer);
                                                                                                                                constantValue = valueBuffer.readInt32();
                                                                                                                            } catch (e) {
                                                                                                                                // Could not read constant value
                                                                                                                            }
                                                                                                                        }
                                                                                                                    }
                                                                                                                }
                                                                                                            } catch (e) {
                                                                                                                // Could not get field flags
                                                                                                            }
                                                                                                        }
                                                                                                        
                                                                                                        classInfo.fields.push({
                                                                                                            name: fieldName,
                                                                                                            type: fieldType,
                                                                                                            address: fieldPtr.toString(),
                                                                                                            flags: fieldFlags,
                                                                                                            isConstant: isConstant
                                                                                                        });
                                                                                                        
                                                                                                        // Store constant metadata (value will be extracted in post-processing)
                                                                                                        if (isConstant) {
                                                                                                            classInfo.constants.push({
                                                                                                                name: fieldName,
                                                                                                                value: null, // Will be extracted later to avoid timeout
                                                                                                                type: fieldType,
                                                                                                                address: fieldPtr.toString()
                                                                                                            });
                                                                                                            // Don't store in fieldNumbers yet - value not available
                                                                                                        }
                                                                                                    }
                                                                                                } catch (e) {
                                                                                                    // Skip this field
                                                                                                }
                                                                                            }
                                                                                        }
                                                                                    }
                                                                                } catch (e) {
                                                                                    // Could not get fields
                                                                                }
                                                                            }
                                                                            
                                                                            // Try to get methods if available
                                                                            if (funcs.il2cpp_class_get_methods) {
                                                                                let methodsAddr = funcs.il2cpp_class_get_methods;
                                                                                if (typeof methodsAddr === 'number') {
                                                                                    methodsAddr = ptr(methodsAddr);
                                                                                }
                                                                                
                                                                                try {
                                                                                    const GetMethods = new NativeFunction(
                                                                                        methodsAddr,
                                                                                        "pointer",
                                                                                        [Il2CppClass, "pointer"],
                                                                                        'win64'
                                                                                    );
                                                                                    
                                                                                    const methodSizePtr = Memory.alloc(Process.pointerSize);
                                                                                    const methodsPtr = GetMethods(classPtr, methodSizePtr);
                                                                                    if (methodsPtr && !methodsPtr.isNull()) {
                                                                                        const actualMethodCount = methodSizePtr.readUInt();
                                                                                        
                                                                                        // First pass: collect all methods with their return types
                                                                                        const methodsList = [];
                                                                                        // Reduce limit to avoid timeout during script loading
                                                                                        for (let k = 0; k < Math.min(actualMethodCount, 50); k++) {
                                                                                            try {
                                                                                                const methodPtr = methodsPtr.add(k * Process.pointerSize).readPointer();
                                                                                                if (methodPtr && !methodPtr.isNull()) {
                                                                                                    let methodName = "unknown";
                                                                                                    let returnType = "unknown";
                                                                                                    
                                                                                                    // Get method name
                                                                                                    if (funcs.il2cpp_method_get_name) {
                                                                                                        let methodNameAddr = funcs.il2cpp_method_get_name;
                                                                                                        if (typeof methodNameAddr === 'number') {
                                                                                                            methodNameAddr = ptr(methodNameAddr);
                                                                                                        }
                                                                                                        
                                                                                                        const GetMethodName = new NativeFunction(
                                                                                                            methodNameAddr,
                                                                                                            "pointer",
                                                                                                            [Il2CppMethod],
                                                                                                            'win64'
                                                                                                        );
                                                                                                        const namePtr = GetMethodName(methodPtr);
                                                                                                        if (namePtr && !namePtr.isNull()) {
                                                                                                            methodName = namePtr.readUtf8String();
                                                                                                        }
                                                                                                    }
                                                                                                    
                                                                                                    // Get return type (for property detection)
                                                                                                    if (funcs.il2cpp_method_get_return_type && funcs.il2cpp_type_get_name) {
                                                                                                        try {
                                                                                                            let returnTypeAddr = funcs.il2cpp_method_get_return_type;
                                                                                                            if (typeof returnTypeAddr === 'number') {
                                                                                                                returnTypeAddr = ptr(returnTypeAddr);
                                                                                                            }
                                                                                                            
                                                                                                            const GetReturnType = new NativeFunction(
                                                                                                                returnTypeAddr,
                                                                                                                "pointer", // Il2CppType*
                                                                                                                [Il2CppMethod],
                                                                                                                'win64'
                                                                                                            );
                                                                                                            const typePtr = GetReturnType(methodPtr);
                                                                                                            if (typePtr && !typePtr.isNull()) {
                                                                                                                let typeNameAddr = funcs.il2cpp_type_get_name;
                                                                                                                if (typeof typeNameAddr === 'number') {
                                                                                                                    typeNameAddr = ptr(typeNameAddr);
                                                                                                                }
                                                                                                                
                                                                                                                const GetTypeName = new NativeFunction(
                                                                                                                    typeNameAddr,
                                                                                                                    "pointer",
                                                                                                                    ["pointer"], // Il2CppType*
                                                                                                                    'win64'
                                                                                                                );
                                                                                                                const typeNamePtr = GetTypeName(typePtr);
                                                                                                                if (typeNamePtr && !typeNamePtr.isNull()) {
                                                                                                                    returnType = typeNamePtr.readUtf8String();
                                                                                                                }
                                                                                                            }
                                                                                                        } catch (e) {
                                                                                                            // Could not get return type
                                                                                                        }
                                                                                                    }
                                                                                                    
                                                                                                    methodsList.push({
                                                                                                        name: methodName,
                                                                                                        returnType: returnType,
                                                                                                        address: methodPtr.toString(),
                                                                                                        methodPtr: methodPtr
                                                                                                    });
                                                                                                }
                                                                                            } catch (e) {
                                                                                                // Skip this method
                                                                                            }
                                                                                        }
                                                                                        
                                                                                        // Second pass: identify properties from get_/set_ methods
                                                                                        const propertyMap = {};
                                                                                        for (const method of methodsList) {
                                                                                            const methodName = method.name;
                                                                                            
                                                                                            // Check if it's a getter or setter
                                                                                            if (methodName.startsWith("get_")) {
                                                                                                const propName = methodName.substring(4); // Remove "get_"
                                                                                                if (!propertyMap[propName]) {
                                                                                                    propertyMap[propName] = {
                                                                                                        name: propName,
                                                                                                        getter: methodName,
                                                                                                        setter: null,
                                                                                                        type: method.returnType,
                                                                                                        getterAddress: method.address
                                                                                                    };
                                                                                                } else {
                                                                                                    propertyMap[propName].getter = methodName;
                                                                                                    propertyMap[propName].type = method.returnType;
                                                                                                    propertyMap[propName].getterAddress = method.address;
                                                                                                }
                                                                                            } else if (methodName.startsWith("set_")) {
                                                                                                const propName = methodName.substring(4); // Remove "set_"
                                                                                                if (!propertyMap[propName]) {
                                                                                                    propertyMap[propName] = {
                                                                                                        name: propName,
                                                                                                        getter: null,
                                                                                                        setter: methodName,
                                                                                                        type: "unknown",
                                                                                                        setterAddress: method.address
                                                                                                    };
                                                                                                } else {
                                                                                                    propertyMap[propName].setter = methodName;
                                                                                                    propertyMap[propName].setterAddress = method.address;
                                                                                                }
                                                                                            }
                                                                                        }
                                                                                        
                                                                                        // Add properties to classInfo
                                                                                        for (const propName in propertyMap) {
                                                                                            const prop = propertyMap[propName];
                                                                                            // Only add if it has at least a getter (properties can be read-only)
                                                                                            if (prop.getter) {
                                                                                                classInfo.properties.push({
                                                                                                    name: prop.name,
                                                                                                    type: prop.type,
                                                                                                    getter: prop.getter,
                                                                                                    setter: prop.setter || null,
                                                                                                    getterAddress: prop.getterAddress,
                                                                                                    setterAddress: prop.setterAddress || null,
                                                                                                    fieldNumber: null // Will be filled when extracting constants
                                                                                                });
                                                                                            }
                                                                                        }
                                                                                        
                                                                                        // Add all methods to classInfo (including getters/setters)
                                                                                        for (const method of methodsList) {
                                                                                            classInfo.methods.push({
                                                                                                name: method.name,
                                                                                                address: method.address,
                                                                                                returnType: method.returnType
                                                                                            });
                                                                                        }
                                                                                    }
                                                                                } catch (e) {
                                                                                    console.log("[WARN] Could not get methods for class " + className + ": " + e.toString());
                                                                                }
                                                                            }
                                                                            
                                                                            assemblyInfo.classes.push(classInfo);
                                                                        }
                                                                    } catch (e) {
                                                                        // Skip this class
                                                                    }
                                                                }
                                                            } else {
                                                                console.log("[WARN] Neither il2cpp_image_get_classes nor il2cpp_image_get_class found - cannot retrieve classes");
                                                            }
                                                        }
                                                    } else {
                                                        console.log("[INFO] Image " + imageName + " has 0 classes or too many classes");
                                                    }
                                                } else {
                                                    console.log("[WARN] il2cpp_image_get_class_count not found - cannot get class count");
                                                }
                                                
                                                result.assemblies.push(assemblyInfo);
                                            }
                                        }
                                    }
                                } catch (e) {
                                    // Skip this assembly
                                }
                            }
                        }
                    }
                    
                    send(JSON.stringify(result, null, 2));
                } catch (e) {
                    send(JSON.stringify({error: e.toString(), stack: e.stack}));
                }
            }
            
            // Wait for IL2CPP, then dump
            console.log("[STEP] Waiting for IL2CPP initialization...");
            waitForIl2CppInit()
                .then(function(funcs) {
                    console.log("[SUCCESS] IL2CPP initialized, starting native dump...");
                    dumpIl2CppNative();
                })
                .catch(function(error) {
                    console.log("[ERROR] " + error.toString());
                    send(JSON.stringify({error: error.toString()}));
                });
        })();  // End of IIFE
        """
        
        try:
            script = self.session.create_script(js_code)
            
            dump_data = None
            dump_received = False
            
            def on_message(message, data, dumper):
                nonlocal dump_data, dump_received
                if message['type'] == 'send':
                    payload = message.get('payload', '')
                    if isinstance(payload, str):
                        # Check for console log messages from script
                        if payload.startswith('[STEP]') or payload.startswith('[INFO]') or payload.startswith('[SUCCESS]') or payload.startswith('[ERROR]') or payload.startswith('[DEBUG]') or payload.startswith('[WARN]'):
                            # Extract and print colored message
                            if payload.startswith('[STEP]'):
                                print(f"{BLUE}{BRIGHT}[SCRIPT] {payload[6:]}{RESET}")
                            elif payload.startswith('[INFO]'):
                                print(f"{CYAN}[SCRIPT] {payload[6:]}{RESET}")
                            elif payload.startswith('[SUCCESS]'):
                                print(f"{GREEN}[SCRIPT] {payload[9:]}{RESET}")
                            elif payload.startswith('[ERROR]'):
                                print(f"{RED}[SCRIPT] {payload[7:]}{RESET}")
                            elif payload.startswith('[DEBUG]'):
                                print(f"{MAGENTA}[SCRIPT] {payload[7:]}{RESET}")
                            elif payload.startswith('[WARN]'):
                                print(f"{YELLOW}[SCRIPT] {payload[6:]}{RESET}")
                            return
                        
                        try:
                            dump_data = json.loads(payload)
                            dump_received = True
                            dumper.log("Dump data received!", "success")
                        except json.JSONDecodeError:
                            dumper.log(f"Received non-JSON: {payload[:100]}", "debug")
                elif message['type'] == 'error':
                    dumper.log(f"Script error: {message.get('stack', '')}", "error")
                    dump_received = True
                else:
                    dumper.log(f"Message: {message}", "debug")
            
            dumper_ref = self  # Make self available in closure
            script.on('message', lambda msg, data: on_message(msg, data, dumper_ref))
            
            # Load script with timeout handling
            self.log("Loading Frida script (this may take a moment for large codebase)...", "info")
            try:
                script.load()
                self.log("Script loaded successfully", "success")
            except Exception as load_error:
                if "timeout" in str(load_error).lower():
                    self.log("Script loading timed out - try reducing extraction limits", "error")
                    self.log("Current limits: 50 methods/class, 30 fields/class, 500 classes/image", "info")
                raise
            
            # Wait for dump to complete (max 10 minutes)
            timeout = 600
            start_time = time.time()
            while not dump_received and (time.time() - start_time) < timeout:
                time.sleep(0.5)
            
            if dump_data:
                if 'error' in dump_data:
                    self.log(f"Dump error: {dump_data['error']}", "error")
                    return False
                
                # Save dump
                output_file = self.output_dir / f"dofus_native_dump_{int(time.time())}.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(dump_data, f, indent=2, ensure_ascii=False)
                
                self.log(f"Dump saved to: {output_file}", "success")
                if 'assemblies' in dump_data:
                    self.log(f"Found {len(dump_data['assemblies'])} assemblies", "success")
                    total_classes = sum(len(a.get('classes', [])) for a in dump_data['assemblies'])
                    self.log(f"Found {total_classes} classes total", "success")
                return True
            else:
                self.log("No dump data received", "error")
                return False
                
        except Exception as e:
            self.log(f"Error during dump: {e}", "error")
            import traceback
            traceback.print_exc()
            return False
    
    def run(self, launcher_path: Optional[str] = None) -> bool:
        """Main execution flow."""
        # Find launcher if not provided
        if not launcher_path:
            launcher_path = self.find_ankama_launcher()
            if not launcher_path:
                self.log("Could not find Ankama Launcher", "error")
                self.log("Please provide the path manually:", "info")
                self.log("python dump_dofus_native.py \"C:\\Path\\To\\Ankama Launcher.exe\"", "info")
                return False
        
        # Spawn launcher with hook
        launcher_pid = self.spawn_launcher_with_hook(launcher_path)
        if not launcher_pid:
            return False
        
        self.log("Launcher should now be visible in its own window", "info")
        self.log("You can interact with it normally to start Dofus", "info")
        self.log("Waiting for launcher to start dofus.exe...", "info")
        
        # Wait for dofus.exe with increased timeout
        dofus_pid = self.wait_for_dofus(launcher_pid, timeout=180)  # 3 minutes
        if not dofus_pid:
            return False
        
        # Small delay to ensure process is stable
        self.log("Dofus.exe found, waiting for process stability...", "info")
        time.sleep(3)
        
        # Attach to dofus.exe
        if not self.attach_to_dofus(dofus_pid):
            return False
        
        # Wait for IL2CPP initialization - increased delay based on research
        self.log("Waiting for IL2CPP to fully initialize (30 seconds)...", "info")
        self.log("Note: IL2CPP initialization can take time, especially after game launch", "debug")
        time.sleep(30)
        
        # Additional check: verify dofus.exe is still running and stable
        try:
            processes = self.device.enumerate_processes()
            dofus_running = any(p.pid == dofus_pid and "dofus" in p.name.lower() for p in processes)
            if not dofus_running:
                self.log("WARNING: dofus.exe process not found!", "warning")
        except:
            pass
        
        # Dump IL2CPP using native API
        success = self.dump_il2cpp_native()
        
        # Cleanup
        if hasattr(self, 'launcher_session') and self.launcher_session:
            try:
                self.launcher_session.detach()
                self.log("Detached from launcher", "info")
            except:
                pass
        
        if self.session:
            try:
                self.session.detach()
                self.log("Detached from dofus.exe", "info")
            except:
                pass
        
        return success


def main():
    launcher_path = sys.argv[1] if len(sys.argv) > 1 else None
    
    dumper = DofusNativeDumper(output_dir="Frida/dumps")
    success = dumper.run(launcher_path)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

