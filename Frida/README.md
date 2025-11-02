# Frida Dofus Dumper

This directory contains tools to dump IL2CPP metadata from `dofus.exe` using Frida.

## Prerequisites

1. **Install Frida** (only requirement):
   ```bash
   pip install frida-tools
   ```

**Note**: `frida-il2cpp-bridge` is NOT required. Method 1 uses only official Frida.

## Usage

### Method 1: Python Script with Native Frida API (Recommended)

**This uses only official Frida - no external dependencies:**

```bash
# Auto-detect launcher
python dump_dofus_native.py

# Or specify launcher path
python dump_dofus_native.py "C:\Path\To\Ankama Launcher.exe"
```

This script:
- Uses Frida native API to directly call IL2CPP functions
- No frida-il2cpp-bridge dependency
- Calls IL2CPP C functions via NativeFunction
- More reliable and stable

### Method 2: Python Script (Alternative - tries to detect IL2Cpp object)

The Python script automatically:
- Finds Ankama Launcher
- Spawns it with child process monitoring
- Waits for dofus.exe to start
- Attaches to dofus.exe
- Dumps IL2CPP metadata

```bash
# Auto-detect launcher
python dump_dofus.py

# Or specify launcher path
python dump_dofus.py "C:\Program Files (x86)\Ankama\Launcher\Ankama Launcher.exe"
```

### Method 3: Frida CLI (Manual)

If dofus.exe is already running:

```bash
# Attach to existing dofus.exe process
frida -n "dofus.exe" -l dump_dofus_simple.js --stdio > dump.json
```

### Method 4: PowerShell Script

```powershell
# Auto-detect launcher
.\dump_dofus_cli.ps1

# Or specify launcher path
.\dump_dofus_cli.ps1 -LauncherPath "C:\Path\To\Ankama Launcher.exe"
```

### Method 5: Using frida-il2cpp-bridge CLI (Deprecated - has Python syntax errors)

**This is the most reliable method for complete IL2CPP dumps:**

```bash
# Auto-detect launcher and dump with bridge CLI
python dump_dofus_bridge_direct.py

# Or specify launcher path
python dump_dofus_bridge_direct.py "C:\Path\To\Ankama Launcher.exe"

# With custom wait time (if IL2CPP needs more time to initialize)
python dump_dofus_bridge_direct.py --wait 30
```

### Method 6: Using frida-il2cpp-bridge (Deprecated)

For complete IL2CPP dumps with C# code generation:

```bash
# Auto-detect launcher and dump with bridge
python dump_dofus_with_bridge.py

# Or specify launcher path
python dump_dofus_with_bridge.py "C:\Path\To\Ankama Launcher.exe"

# If dofus.exe is already running
npm exec frida-il2cpp-bridge -- -n "dofus.exe" dump --out-dir dumps --cs-output tree
```

**Note**: This requires `frida-il2cpp-bridge` to be installed:
```bash
npm install -g frida-il2cpp-bridge
```

## How It Works

1. **Ankama Launcher** starts `dofus.exe` as a child process
2. Frida can either:
   - Spawn the launcher and monitor for child processes
   - Attach to an already running `dofus.exe`

3. Once attached to `dofus.exe`, we wait for IL2CPP to initialize
4. We dump IL2CPP metadata:
   - Assemblies
   - Classes
   - Methods
   - Fields

## Output

Dumps are saved to the `dumps/` directory as JSON files:
- `dofus_dump_<timestamp>.json` - IL2CPP metadata

## Troubleshooting

### "frida-il2cpp-bridge CLI has syntax error"
**Known Issue**: The `frida-il2cpp-bridge` CLI has a Python syntax error in some versions.  
**Solution**: Use `dump_dofus.py` instead, which doesn't rely on the CLI:
```bash
python Frida/dump_dofus.py
```

### "dofus.exe not found"
- Make sure Dofus is running
- Check with: `frida-ps | findstr dofus`
- You may need to wait a few seconds after launching

### "IL2CPP not found"
- Wait longer for the game to fully initialize (IL2CPP can take 30-60 seconds)
- The script waits up to 2 minutes for IL2CPP to load
- Make sure you're fully logged into the game before dumping
- Try running the script after the game has fully loaded

### "Permission denied"
- Run as Administrator on Windows
- Some games have anti-debugging measures

## References

- [Frida Documentation](https://frida.re/docs/)
- [Frida CLI](https://frida.re/docs/frida-cli/)
- [frida-il2cpp-bridge](https://github.com/vfsfitvnm/frida-il2cpp-bridge)

