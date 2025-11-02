// Simple Frida script to dump IL2CPP from dofus.exe
// Usage: frida -n "dofus.exe" -l dump_dofus_simple.js

// Wait for IL2CPP to be available
function waitForIl2Cpp() {
    return new Promise((resolve, reject) => {
        const maxAttempts = 30;
        let attempts = 0;
        
        const checkIl2Cpp = () => {
            attempts++;
            try {
                if (typeof Il2Cpp !== 'undefined' && Il2Cpp.perform) {
                    console.log("[+] IL2CPP found!");
                    resolve();
                } else if (attempts >= maxAttempts) {
                    reject(new Error("IL2CPP not found after 30 attempts"));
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

// Dump IL2CPP metadata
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
                } catch (e) {
                    // Ignore errors
                }
                
                assemblyInfo.classes.push(classInfo);
            });
        } catch (e) {
            // Ignore errors
        }
        
        result.assemblies.push(assemblyInfo);
    });
    
    return result;
}

// Main execution
waitForIl2Cpp()
    .then(function() {
        console.log("[+] Starting IL2CPP dump...");
        const dump = dumpIl2Cpp();
        send(JSON.stringify(dump, null, 2));
        console.log("[+] Dump complete!");
    })
    .catch(function(error) {
        console.log("[-] Error: " + error.toString());
        send(JSON.stringify({error: error.toString()}));
    });

