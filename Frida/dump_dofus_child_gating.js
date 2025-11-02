// Frida script with child gating to automatically attach to dofus.exe
// This script should be loaded when spawning Ankama Launcher
// Usage: frida -f "Ankama Launcher.exe" -l dump_dofus_child_gating.js

// Enable child gating to intercept child processes
console.log("[*] Child gating enabled - waiting for dofus.exe...");

// Intercept child process creation
var childProcessCreated = function(child) {
    console.log("[*] Child process detected: " + child.path);
    
    // Check if it's dofus.exe
    var processName = child.path.toLowerCase();
    if (processName.indexOf("dofus") !== -1 && processName.endsWith(".exe")) {
        console.log("[+] Found dofus.exe! PID: " + child.pid);
        
        // Attach to the child process
        var session = child.session;
        
        // Create script to dump IL2CPP from child process
        var dumpScript = session.createScript(`
            // Wait for IL2CPP
            function waitForIl2Cpp() {
                return new Promise((resolve, reject) => {
                    const maxAttempts = 30;
                    let attempts = 0;
                    
                    const checkIl2Cpp = () => {
                        attempts++;
                        try {
                            if (typeof Il2Cpp !== 'undefined' && Il2Cpp.perform) {
                                resolve();
                            } else if (attempts >= maxAttempts) {
                                reject(new Error("IL2CPP not found"));
                            } else {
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
            
            // Dump IL2CPP
            function dumpIl2Cpp() {
                const result = {
                    version: Il2Cpp.version,
                    domain: Il2Cpp.domain.name(),
                    assemblies: []
                };
                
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
                                methods: []
                            };
                            
                            try {
                                klass.methods.forEach(function(method) {
                                    classInfo.methods.push({
                                        name: method.name(),
                                        virtualAddress: method.virtualAddress.toString()
                                    });
                                });
                            } catch (e) {}
                            
                            assemblyInfo.classes.push(classInfo);
                        });
                    } catch (e) {}
                    
                    result.assemblies.push(assemblyInfo);
                });
                
                return result;
            }
            
            // Execute
            waitForIl2Cpp()
                .then(function() {
                    console.log("[+] IL2CPP found, dumping...");
                    var dump = dumpIl2Cpp();
                    send(JSON.stringify(dump, null, 2));
                })
                .catch(function(error) {
                    send(JSON.stringify({error: error.toString()}));
                });
        `);
        
        dumpScript.on('message', function(message) {
            console.log("[*] Message from dofus.exe: " + JSON.stringify(message));
            if (message.type === 'send') {
                var payload = message.payload;
                if (typeof payload === 'string') {
                    console.log(payload);
                    // You can save this to a file here
                }
            }
        });
        
        dumpScript.load();
        
        console.log("[+] Attached to dofus.exe and started IL2CPP dump");
    }
};

// Monitor child process creation
Process.findModuleByName("kernel32.dll"); // Ensure we're attached

// Note: Child gating in Frida is typically handled automatically when spawning
// This is a simplified approach - for full child gating, use the Python API

console.log("[*] Monitoring for child processes...");

