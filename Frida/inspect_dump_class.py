#!/usr/bin/env python3
"""Inspect a specific class in the dump to understand its structure."""

import json
import sys
from pathlib import Path


def inspect_class(dump_path: Path, class_name: str = None):
    """Inspect a specific class or first IMessage class."""
    with open(dump_path, 'r', encoding='utf-8') as f:
        dump = json.load(f)
    
    for assembly in dump.get('assemblies', []):
        if 'Protocol' not in assembly.get('name', '') or 'Sentry' in assembly.get('name', ''):
            continue
        
        for cls in assembly.get('classes', []):
            # Find first IMessage class or specific class
            interfaces = cls.get('interfaces', [])
            has_imessage = any('IMessage' in iface for iface in interfaces)
            
            if (class_name and cls.get('name') == class_name) or (not class_name and has_imessage):
                print(f"\n=== Class: {cls.get('name')} ===")
                print(f"Namespace: {cls.get('namespace')}")
                print(f"Interfaces: {cls.get('interfaces', [])}")
                print(f"\nMethods ({len(cls.get('methods', []))}):")
                for i, m in enumerate(cls.get('methods', [])[:20]):
                    print(f"  {i}: '{m.get('name', '')}' (ret: {m.get('returnType', 'unknown')})")
                
                print(f"\nFields ({len(cls.get('fields', []))}):")
                for i, f in enumerate(cls.get('fields', [])[:20]):
                    const_str = " [CONSTANT]" if f.get('isConstant') else ""
                    print(f"  {i}: {f.get('name', '')} : {f.get('type', 'unknown')}{const_str}")
                
                print(f"\nConstants ({len(cls.get('constants', []))}):")
                for c in cls.get('constants', [])[:20]:
                    print(f"  {c.get('name', '')} = {c.get('value')} ({c.get('type', 'unknown')})")
                
                print(f"\nProperties ({len(cls.get('properties', []))}):")
                for p in cls.get('properties', []):
                    print(f"  {p.get('name', '')} : {p.get('type', 'unknown')}")
                
                if class_name:
                    return
                
                # Only show first example
                break


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python inspect_dump_class.py <dump_json_path> [class_name]")
        sys.exit(1)
    
    dump_path = Path(sys.argv[1])
    class_name = sys.argv[2] if len(sys.argv) > 2 else None
    
    inspect_class(dump_path, class_name)

