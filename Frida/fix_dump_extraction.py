#!/usr/bin/env python3
"""
Analyse why properties aren't being extracted and create a comprehensive extractor.
The issue: get_/set_ methods have empty/obfuscated names, so we need to:
1. Use fields + constants to infer properties
2. Match constants (field numbers) with fields by order
3. Filter based on IMessage interface
"""

import json
import sys
from pathlib import Path
from typing import List, Dict, Any


def extract_complete_protobuf_messages(dump_path: Path) -> List[Dict[str, Any]]:
    """Extract protobuf messages using all available information."""
    print(f"Reading dump from: {dump_path}")
    
    with open(dump_path, 'r', encoding='utf-8') as f:
        dump = json.load(f)
    
    protobuf_messages = []
    
    for assembly in dump.get('assemblies', []):
        assembly_name = assembly.get('name', 'unknown')
        
        # Only Protocol assemblies (skip Sentry)
        if 'Protocol' not in assembly_name or 'Sentry' in assembly_name:
            continue
        
        print(f"Analyzing: {assembly_name}")
        
        for cls in assembly.get('classes', []):
            class_name = cls.get('name', '')
            namespace = cls.get('namespace', '')
            
            # Skip compiler-generated classes
            if class_name in ["<Module>", "<>c", "MonoScriptData"]:
                continue
            
            # Check if implements IMessage (strongest indicator)
            interfaces = cls.get('interfaces', [])
            has_imessage = any('IMessage' in iface or 'Google.Protobuf' in iface for iface in interfaces)
            
            if not has_imessage:
                continue
            
            # Extract properties from fields and constants
            fields = cls.get('fields', [])
            constants = cls.get('constants', [])
            
            # Filter: constants are field numbers, non-constant fields might be properties
            field_numbers = sorted([c for c in constants if c.get('value') is not None],
                                  key=lambda c: c.get('value', 0))
            
            # Get non-constant fields that might be properties
            # In protobuf, private fields back properties
            candidate_fields = [f for f in fields 
                               if not f.get('isConstant', False)]
            
            # Build properties array
            properties = []
            
            # Match fields to field numbers by order
            # Field numbers are usually 1, 2, 3... matching field order
            for idx, field in enumerate(candidate_fields):
                field_name = field.get('name', f'property_{idx}')
                field_type = field.get('type', 'unknown')
                
                # Field number is usually idx + 1 (protobuf field numbers start at 1)
                field_number = idx + 1 if idx < 20 else None  # Reasonable limit
                
                # But prefer actual constant value if we have field_numbers
                if idx < len(field_numbers):
                    field_number = field_numbers[idx].get('value')
                
                properties.append({
                    'Type': field_type,
                    'Name': field_name,
                    'FieldNumber': field_number
                })
            
            # If no fields found, check if it's a message with no properties
            # (some messages might be empty or only have special properties)
            
            # Determine message type
            is_command = class_name.endswith('Cmd') or class_name.endswith('Command')
            is_event = class_name.endswith('Evt') or class_name.endswith('Event')
            is_data = not (is_command or is_event)
            
            message_info = {
                'TypeName': class_name,
                'Namespace': namespace,
                'FullName': f"{namespace}.{class_name}" if namespace else class_name,
                'Properties': properties,
                'IsCommand': is_command,
                'IsEvent': is_event,
                'IsData': is_data,
                'IsObfuscated': len(class_name) <= 4 and not class_name[0].isupper() if class_name else False
            }
            
            protobuf_messages.append(message_info)
    
    protobuf_messages.sort(key=lambda m: m['FullName'])
    return protobuf_messages


def main():
    if len(sys.argv) < 2:
        print("Usage: python fix_dump_extraction.py <dump_json_path>")
        sys.exit(1)
    
    dump_path = Path(sys.argv[1])
    if not dump_path.exists():
        print(f"Error: Dump file not found: {dump_path}")
        sys.exit(1)
    
    output_dir = dump_path.parent / "analysis"
    output_dir.mkdir(exist_ok=True)
    
    print("Extracting protobuf messages from IMessage implementations...")
    messages = extract_complete_protobuf_messages(dump_path)
    
    print(f"\n[+] Found {len(messages)} protobuf messages")
    
    # Save
    output_file = output_dir / "protobuf_messages_fixed.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(messages, f, indent=2, ensure_ascii=False)
    print(f"[+] Saved to: {output_file}")
    
    # Statistics
    with_props = [m for m in messages if len(m['Properties']) > 0]
    print(f"\nStatistics:")
    print(f"  - Total messages: {len(messages)}")
    print(f"  - With properties: {len(with_props)}")
    print(f"  - Commands: {len([m for m in messages if m['IsCommand']])}")
    print(f"  - Events: {len([m for m in messages if m['IsEvent']])}")
    print(f"  - Data: {len([m for m in messages if m['IsData']])}")
    
    # Show examples
    if with_props:
        print(f"\nExample messages with properties:")
        for msg in with_props[:5]:
            print(f"\n  {msg['TypeName']}: {len(msg['Properties'])} properties")
            for prop in msg['Properties'][:3]:
                fn = f" (Field #{prop.get('FieldNumber')})" if prop.get('FieldNumber') else ""
                print(f"    - {prop['Type']} {prop['Name']}{fn}")


if __name__ == "__main__":
    main()

