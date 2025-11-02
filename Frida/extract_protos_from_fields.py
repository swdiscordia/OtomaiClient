#!/usr/bin/env python3
"""
Extract protobuf messages from Frida dump using fields and constants.
Since method names are obfuscated, we extract from:
1. Fields (private fields that back properties)
2. Constants (field numbers like "emdb = 1")
3. Interfaces (IMessage implementations)
"""

import json
import sys
from pathlib import Path
from typing import List, Dict, Any


def is_obfuscated_name(name: str) -> bool:
    """Check if a name looks obfuscated."""
    if not name or name in ["<Module>", "MonoScriptData", "<>c"]:
        return False
    # Short names (≤4 chars) that don't follow PascalCase are likely obfuscated
    if len(name) <= 4 and not (name and name[0].isupper() and name[1:].islower()):
        return True
    return False


def extract_protobuf_messages_from_fields(dump_path: Path) -> List[Dict[str, Any]]:
    """Extract protobuf messages using fields and constants."""
    print(f"Reading dump from: {dump_path}")
    
    with open(dump_path, 'r', encoding='utf-8') as f:
        dump = json.load(f)
    
    protobuf_messages = []
    
    print(f"Analyzing {len(dump.get('assemblies', []))} assemblies...")
    
    for assembly in dump.get('assemblies', []):
        assembly_name = assembly.get('name', 'unknown')
        
        # Focus on Protocol assemblies (skip Sentry)
        if 'Protocol' not in assembly_name or 'Sentry' in assembly_name:
            continue
        
        print(f"\nAnalyzing assembly: {assembly_name}")
        
        for cls in assembly.get('classes', []):
            class_name = cls.get('name', '')
            namespace = cls.get('namespace', '')
            
            # Skip compiler-generated and obfuscated-only classes
            if class_name in ["<Module>", "<>c", "MonoScriptData"]:
                continue
            
            # Check if implements IMessage
            interfaces = cls.get('interfaces', [])
            has_imessage = any('IMessage' in iface or 'Google.Protobuf' in iface for iface in interfaces)
            
            # Check if has properties (extracted from get_/set_)
            has_properties = len(cls.get('properties', [])) > 0
            
            # Check if has constants (field numbers)
            has_constants = len(cls.get('constants', [])) > 0
            
            # Check if has fields that might be properties
            fields = cls.get('fields', [])
            has_relevant_fields = any(
                not f.get('isConstant', False) and 
                not is_obfuscated_name(f.get('name', ''))
                for f in fields
            )
            
            # Must have at least one of: IMessage interface, properties, or relevant fields + constants
            if not (has_imessage or has_properties or (has_relevant_fields and has_constants)):
                continue
            
            # Extract properties from multiple sources
            properties = []
            
            # Method 1: Use extracted properties (from get_/set_ methods)
            properties_list = cls.get('properties', [])
            if properties_list:
                constants = cls.get('constants', [])
                field_numbers = cls.get('fieldNumbers', {})
                
                # Sort constants by value
                constants_sorted = sorted([c for c in constants if c.get('value') is not None],
                                         key=lambda c: c.get('value', 0))
                
                for idx, prop in enumerate(properties_list):
                    prop_name = prop.get('name', 'unknown')
                    prop_type = prop.get('type', 'unknown')
                    field_number = None
                    
                    # Try to find field number by order
                    if idx < len(constants_sorted):
                        field_number = constants_sorted[idx].get('value')
                    
                    properties.append({
                        'Type': prop_type,
                        'Name': prop_name,
                        'FieldNumber': field_number
                    })
            
            # Method 2: Extract from fields (if no properties found)
            if not properties:
                # Get all constants sorted by value (these are field numbers)
                constants = sorted([c for c in cls.get('constants', []) if c.get('value') is not None],
                                  key=lambda c: c.get('value', 0))
                
                # Get all non-constant fields (these might be properties)
                non_constant_fields = [f for f in fields 
                                      if not f.get('isConstant', False) 
                                      and not is_obfuscated_name(f.get('name', ''))]
                
                # Match fields to constants by order
                for idx, field in enumerate(non_constant_fields):
                    field_name = field.get('name', 'field_unknown')
                    field_type = field.get('type', 'unknown')
                    field_number = None
                    
                    if idx < len(constants):
                        field_number = constants[idx].get('value')
                    
                    properties.append({
                        'Type': field_type,
                        'Name': field_name,
                        'FieldNumber': field_number
                    })
            
            # Only add if we found properties or it's clearly a protobuf message
            if not properties and not has_imessage:
                continue
            
            # Determine message type
            is_command = class_name.endswith('Cmd') or class_name.endswith('Command')
            is_event = class_name.endswith('Evt') or class_name.endswith('Event')
            is_data = not (is_command or is_event)
            
            is_obfuscated = is_obfuscated_name(class_name)
            
            message_info = {
                'TypeName': class_name,
                'Namespace': namespace,
                'FullName': f"{namespace}.{class_name}" if namespace else class_name,
                'Properties': properties,
                'IsCommand': is_command,
                'IsEvent': is_event,
                'IsData': is_data,
                'IsObfuscated': is_obfuscated
            }
            
            protobuf_messages.append(message_info)
    
    # Sort by FullName
    protobuf_messages.sort(key=lambda m: m['FullName'])
    
    return protobuf_messages


def main():
    if len(sys.argv) < 2:
        print("Usage: python extract_protos_from_fields.py <dump_json_path>")
        print("Example: python extract_protos_from_fields.py Frida/dumps/dofus_native_dump_1762082117.json")
        sys.exit(1)
    
    dump_path = Path(sys.argv[1])
    if not dump_path.exists():
        print(f"Error: Dump file not found: {dump_path}")
        sys.exit(1)
    
    output_dir = dump_path.parent / "analysis"
    output_dir.mkdir(exist_ok=True)
    
    # Extract protobuf messages
    print("Extracting protobuf messages from fields and constants...")
    protobuf_messages = extract_protobuf_messages_from_fields(dump_path)
    
    print(f"\n[+] Found {len(protobuf_messages)} protobuf messages")
    
    # Save in message-registry.json format
    messages_file = output_dir / "protobuf_messages_from_fields.json"
    with open(messages_file, 'w', encoding='utf-8') as f:
        json.dump(protobuf_messages, f, indent=2, ensure_ascii=False)
    print(f"[+] Saved protobuf messages to: {messages_file}")
    
    # Statistics
    commands = [m for m in protobuf_messages if m['IsCommand']]
    events = [m for m in protobuf_messages if m['IsEvent']]
    data = [m for m in protobuf_messages if m['IsData']]
    with_props = [m for m in protobuf_messages if len(m['Properties']) > 0]
    
    print(f"\nStatistics:")
    print(f"  - Commands (Cmd): {len(commands)}")
    print(f"  - Events (Evt): {len(events)}")
    print(f"  - Data Messages: {len(data)}")
    print(f"  - With Properties: {len(with_props)}")
    print(f"  - Total: {len(protobuf_messages)}")
    
    # Show some examples with properties
    examples = [m for m in protobuf_messages if len(m['Properties']) > 0][:5]
    if examples:
        print(f"\nExample messages with properties (first {len(examples)}):")
        for msg in examples:
            print(f"  - {msg['TypeName']} ({msg['Namespace']}): {len(msg['Properties'])} properties")
            for prop in msg['Properties'][:3]:
                fn = f" (Field #{prop.get('FieldNumber')})" if prop.get('FieldNumber') else ""
                print(f"      {prop['Type']} {prop['Name']}{fn}")


if __name__ == "__main__":
    main()

