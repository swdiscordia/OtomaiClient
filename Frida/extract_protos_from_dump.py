#!/usr/bin/env python3
"""
Extract protobuf messages from Frida IL2CPP dump and format them like message-registry.json
This script filters Protocol assemblies and extracts messages with properties.
"""

import json
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional


def is_obfuscated_name(name: str) -> bool:
    """Check if a name looks obfuscated."""
    if not name or name in ["<Module>", "MonoScriptData"]:
        return False
    # Short names (≤4 chars) that don't follow PascalCase are likely obfuscated
    if len(name) <= 4 and not (name and name[0].isupper() and name[1:].islower()):
        return True
    # Names with only lowercase letters and no vowels pattern
    if len(name) <= 6 and name.islower() and not any(c in name for c in 'aeiou'):
        return True
    return False


def is_protobuf_message(cls: Dict[str, Any], assembly_name: str) -> bool:
    """Check if a class is a protobuf message."""
    # Check if in Protocol assembly
    is_protocol_assembly = 'Protocol' in assembly_name or 'protocol' in assembly_name.lower()
    
    # Skip Sentry.Protocol (not game protocol)
    if 'Sentry' in assembly_name:
        return False
    
    # Check if implements IMessage
    interfaces = cls.get('interfaces', [])
    has_imessage = any('IMessage' in iface or 'Google.Protobuf' in iface for iface in interfaces)
    
    # Check if marked as protobuf message
    is_protobuf_flag = cls.get('isProtobufMessage', False)
    
    # Check if has properties (protobuf messages have get/set properties)
    has_properties = len(cls.get('properties', [])) > 0
    
    # Must be in Protocol assembly and (have IMessage OR have properties OR not obfuscated)
    class_name = cls.get('name', '')
    is_obfuscated = is_obfuscated_name(class_name)
    
    return (
        is_protocol_assembly and 
        (has_imessage or is_protobuf_flag or (has_properties and not is_obfuscated))
    )


def extract_protobuf_messages(dump_path: Path) -> List[Dict[str, Any]]:
    """Extract protobuf messages from IL2CPP dump."""
    print(f"Reading dump from: {dump_path}")
    
    with open(dump_path, 'r', encoding='utf-8') as f:
        dump = json.load(f)
    
    protobuf_messages = []
    
    print(f"Analyzing {len(dump.get('assemblies', []))} assemblies...")
    
    for assembly in dump.get('assemblies', []):
        assembly_name = assembly.get('name', 'unknown')
        
        # Focus on Protocol assemblies
        if 'Protocol' not in assembly_name and 'protocol' not in assembly_name.lower():
            continue
        
        # Skip Sentry.Protocol
        if 'Sentry' in assembly_name:
            continue
        
        print(f"\nAnalyzing assembly: {assembly_name}")
        
        for cls in assembly.get('classes', []):
            class_name = cls.get('name', '')
            namespace = cls.get('namespace', '')
            
            # Skip if obfuscated (unless it has IMessage interface)
            is_obfuscated = is_obfuscated_name(class_name)
            if is_obfuscated and not any('IMessage' in iface for iface in cls.get('interfaces', [])):
                continue
            
            # Check if it's a protobuf message
            if not is_protobuf_message(cls, assembly_name):
                continue
            
            # Extract properties
            properties_list = cls.get('properties', [])
            constants = cls.get('constants', [])
            field_numbers = cls.get('fieldNumbers', {})
            
            # Build properties array
            properties = []
            
            if properties_list:
                # Sort constants by value (field numbers are usually in ascending order)
                constants_sorted = sorted([c for c in constants if c.get('value') is not None], 
                                         key=lambda c: c.get('value', 0))
                
                # Map field numbers to properties
                for idx, prop in enumerate(properties_list):
                    prop_name = prop.get('name', 'unknown')
                    prop_type = prop.get('type', 'unknown')
                    field_number = None
                    
                    # Try to find matching field number by name (if constant name matches property name)
                    for const in constants:
                        const_name = const.get('name', '')
                        if const_name and prop_name:
                            # Check if constant name might match property name
                            if prop_name.lower() in const_name.lower() or const_name.lower() in prop_name.lower():
                                field_number = const.get('value')
                                break
                    
                    # Method 2: Use order-based mapping (fallback)
                    if field_number is None and idx < len(constants_sorted):
                        field_number = constants_sorted[idx].get('value')
                    
                    # Method 3: Direct lookup in fieldNumbers
                    if field_number is None and prop_name in field_numbers:
                        field_number = field_numbers[prop_name]
                    
                    properties.append({
                        'Type': prop_type,
                        'Name': prop_name,
                        'FieldNumber': field_number
                    })
            else:
                # Fallback: use fields if no properties found
                for field in cls.get('fields', []):
                    field_name = field.get('name', 'field_unknown')
                    field_type = field.get('type', 'unknown')
                    
                    # Skip obfuscated field names and constants
                    if not is_obfuscated_name(field_name) and not field.get('isConstant', False):
                        properties.append({
                            'Type': field_type,
                            'Name': field_name,
                            'FieldNumber': None
                        })
            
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
                'IsObfuscated': is_obfuscated
            }
            
            protobuf_messages.append(message_info)
    
    # Sort by FullName for consistency
    protobuf_messages.sort(key=lambda m: m['FullName'])
    
    return protobuf_messages


def main():
    if len(sys.argv) < 2:
        print("Usage: python extract_protos_from_dump.py <dump_json_path>")
        print("Example: python extract_protos_from_dump.py Frida/dumps/dofus_native_dump_1762082117.json")
        sys.exit(1)
    
    dump_path = Path(sys.argv[1])
    if not dump_path.exists():
        print(f"Error: Dump file not found: {dump_path}")
        sys.exit(1)
    
    output_dir = dump_path.parent / "analysis"
    output_dir.mkdir(exist_ok=True)
    
    # Extract protobuf messages
    print("Extracting protobuf messages...")
    protobuf_messages = extract_protobuf_messages(dump_path)
    
    print(f"\n[+] Found {len(protobuf_messages)} protobuf messages")
    
    # Save in message-registry.json format
    messages_file = output_dir / "protobuf_messages_from_dump.json"
    with open(messages_file, 'w', encoding='utf-8') as f:
        json.dump(protobuf_messages, f, indent=2, ensure_ascii=False)
    print(f"[+] Saved protobuf messages to: {messages_file}")
    
    # Statistics
    commands = [m for m in protobuf_messages if m['IsCommand']]
    events = [m for m in protobuf_messages if m['IsEvent']]
    data = [m for m in protobuf_messages if m['IsData']]
    
    print(f"\nStatistics:")
    print(f"  - Commands (Cmd): {len(commands)}")
    print(f"  - Events (Evt): {len(events)}")
    print(f"  - Data Messages: {len(data)}")
    print(f"  - Total: {len(protobuf_messages)}")
    
    # Show some examples
    print(f"\nExample messages (first 5):")
    for msg in protobuf_messages[:5]:
        print(f"  - {msg['TypeName']} ({msg['Namespace']}): {len(msg['Properties'])} properties")


if __name__ == "__main__":
    main()

