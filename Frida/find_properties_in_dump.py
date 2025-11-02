#!/usr/bin/env python3
"""
Find properties (get_/set_ methods) in the Frida dump to understand why they're not being extracted.
"""

import json
import sys
from pathlib import Path
from collections import defaultdict


def analyze_methods(dump_path: Path):
    """Analyze methods in the dump to find get_/set_ patterns."""
    print(f"Reading dump from: {dump_path}")
    
    with open(dump_path, 'r', encoding='utf-8') as f:
        dump = json.load(f)
    
    protocol_assemblies = [a for a in dump.get('assemblies', []) 
                          if 'Protocol' in a.get('name', '') and 'Sentry' not in a.get('name', '')]
    
    print(f"Found {len(protocol_assemblies)} Protocol assemblies\n")
    
    get_methods = []
    set_methods = []
    all_methods = []
    
    for assembly in protocol_assemblies:
        assembly_name = assembly.get('name', '')
        print(f"Analyzing: {assembly_name}")
        
        for cls in assembly.get('classes', []):
            class_name = cls.get('name', '')
            methods = cls.get('methods', [])
            
            for method in methods:
                method_name = method.get('name', '')
                
                all_methods.append({
                    'assembly': assembly_name,
                    'class': class_name,
                    'method': method_name
                })
                
                if method_name.startswith('get_'):
                    get_methods.append({
                        'assembly': assembly_name,
                        'class': class_name,
                        'method': method_name
                    })
                elif method_name.startswith('set_'):
                    set_methods.append({
                        'assembly': assembly_name,
                        'class': class_name,
                        'method': method_name
                    })
    
    print(f"\nTotal methods found: {len(all_methods)}")
    print(f"get_ methods found: {len(get_methods)}")
    print(f"set_ methods found: {len(set_methods)}")
    
    if get_methods:
        print(f"\nExample get_ methods (first 10):")
        for m in get_methods[:10]:
            print(f"  {m['class']}.{m['method']}")
    
    if set_methods:
        print(f"\nExample set_ methods (first 10):")
        for m in set_methods[:10]:
            print(f"  {m['class']}.{m['method']}")
    
    # Check a specific class
    if protocol_assemblies:
        example_assembly = protocol_assemblies[0]
        example_classes = [c for c in example_assembly.get('classes', []) 
                          if len(c.get('methods', [])) > 0][:3]
        
        print(f"\n\nExample classes from {example_assembly.get('name')}:")
        for cls in example_classes:
            print(f"\nClass: {cls.get('name')} ({cls.get('namespace')})")
            print(f"  Methods: {len(cls.get('methods', []))}")
            print(f"  Properties array: {len(cls.get('properties', []))}")
            print(f"  First 10 method names:")
            for m in cls.get('methods', [])[:10]:
                print(f"    - {m.get('name', 'unknown')}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python find_properties_in_dump.py <dump_json_path>")
        sys.exit(1)
    
    analyze_methods(Path(sys.argv[1]))

