#!/usr/bin/env python3
"""Find classes that have fields and constants to understand the structure."""

import json
import sys
from pathlib import Path


def find_classes_with_data(dump_path: Path):
    """Find IMessage classes with fields/constants."""
    with open(dump_path, 'r', encoding='utf-8') as f:
        dump = json.load(f)
    
    interesting_classes = []
    
    for assembly in dump.get('assemblies', []):
        if 'Protocol' not in assembly.get('name', '') or 'Sentry' in assembly.get('name', ''):
            continue
        
        for cls in assembly.get('classes', []):
            interfaces = cls.get('interfaces', [])
            has_imessage = any('IMessage' in iface for iface in interfaces)
            
            if not has_imessage:
                continue
            
            fields = cls.get('fields', [])
            constants = cls.get('constants', [])
            
            if len(fields) > 0 or len(constants) > 0:
                interesting_classes.append({
                    'name': cls.get('name'),
                    'namespace': cls.get('namespace'),
                    'fields': len(fields),
                    'constants': len(constants),
                    'methods': len(cls.get('methods', []))
                })
    
    print(f"Found {len(interesting_classes)} IMessage classes with fields/constants\n")
    
    # Show top 10
    for cls in interesting_classes[:10]:
        print(f"  {cls['name']}: {cls['fields']} fields, {cls['constants']} constants, {cls['methods']} methods")
    
    # Find a class with both fields and constants
    good_class = next((c for c in interesting_classes if c['fields'] > 0 and c['constants'] > 0), None)
    
    if good_class:
        print(f"\n=== Detailed view of class: {good_class['name']} ===")
        # Find it again in dump
        for assembly in dump.get('assemblies', []):
            if 'Protocol' not in assembly.get('name', ''):
                continue
            for cls in assembly.get('classes', []):
                if cls.get('name') == good_class['name']:
                    print(f"\nFields:")
                    for f in cls.get('fields', [])[:10]:
                        print(f"  - {f.get('name', '')} : {f.get('type', 'unknown')} (const: {f.get('isConstant', False)})")
                    
                    print(f"\nConstants:")
                    for c in cls.get('constants', [])[:10]:
                        print(f"  - {c.get('name', '')} = {c.get('value')} ({c.get('type', 'unknown')})")
                    return


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python find_classes_with_fields.py <dump_json_path>")
        sys.exit(1)
    
    find_classes_with_data(Path(sys.argv[1]))

