#!/usr/bin/env python3
"""
Analyze the Frida IL2CPP dump to extract Protobuf messages and identify obfuscated classes.
Based on the approach from: https://github.com/LuaxY/dofus-unity-protocol-builder
"""

import json
import sys
from pathlib import Path
from typing import List, Dict, Any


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


def extract_protobuf_messages(dump_path: Path) -> List[Dict[str, Any]]:
    """Extract protobuf messages from IL2CPP dump."""
    print(f"Reading dump from: {dump_path}")
    
    with open(dump_path, 'r', encoding='utf-8') as f:
        dump = json.load(f)
    
    protobuf_messages = []
    obfuscated_classes = []
    protocol_classes = []
    
    print(f"Analyzing {len(dump.get('assemblies', []))} assemblies...")
    
    for assembly in dump.get('assemblies', []):
        assembly_name = assembly.get('name', 'unknown')
        is_protocol_assembly = 'Protocol' in assembly_name or 'protocol' in assembly_name.lower()
        
        for cls in assembly.get('classes', []):
            class_name = cls.get('name', '')
            namespace = cls.get('namespace', '')
            
            # Check if it's a protobuf message
            is_protobuf = (
                cls.get('isProtobufMessage', False) or
                any('IMessage' in iface or 'Google.Protobuf' in iface 
                    for iface in cls.get('interfaces', [])) or
                (is_protocol_assembly and not is_obfuscated_name(class_name))
            )
            
            is_obfuscated = cls.get('isObfuscated', False) or is_obfuscated_name(class_name)
            
            if is_protobuf:
                # Extract properties from get_/set_ methods (new approach)
                properties = []
                properties_list = cls.get('properties', [])
                field_numbers = cls.get('fieldNumbers', {})
                constants = cls.get('constants', [])
                
                # Sort constants by value (field numbers are usually in ascending order)
                constants_sorted = sorted(constants, key=lambda c: c.get('value', 0))
                
                # Map field numbers to properties
                # Strategy: Since names are obfuscated, we use the order
                # Field numbers are usually in the same order as properties
                for idx, prop in enumerate(properties_list):
                    prop_name = prop.get('name', 'unknown')
                    prop_type = prop.get('type', 'unknown')
                    field_number = None
                    
                    # Try to find matching field number by:
                    # 1. Direct name match (if constants have similar names)
                    # 2. Order-based mapping (constants sorted by value)
                    # 3. Pattern matching (e.g., PropertyNameFieldNumber)
                    
                    # Method 1: Try direct name match in constants
                    for const in constants:
                        const_name = const.get('name', '')
                        # Check if constant name might match property name
                        if const_name and prop_name:
                            # Sometimes constants are named like: "propertyNameFieldNumber"
                            # Or: "PropertyNameFieldNumber"
                            if prop_name.lower() in const_name.lower() or const_name.lower() in prop_name.lower():
                                field_number = const.get('value')
                                break
                    
                    # Method 2: Use order-based mapping (fallback)
                    if field_number is None and idx < len(constants_sorted):
                        # Match by position: first property -> first constant value, etc.
                        field_number = constants_sorted[idx].get('value')
                    
                    properties.append({
                        'Type': prop_type,
                        'Name': prop_name,
                        'FieldNumber': field_number
                    })
                
                # Fallback: if no properties found, use fields (for backward compatibility)
                if not properties:
                    for field in cls.get('fields', []):
                        field_name = field.get('name', 'field_unknown')
                        field_type = field.get('type', 'unknown')
                        
                        # Skip obfuscated field names and private fields
                        if not is_obfuscated_name(field_name) and not field.get('isConstant', False):
                            properties.append({
                                'Type': field_type,
                                'Name': field_name,
                                'FieldNumber': None
                            })
                
                message_info = {
                    'TypeName': class_name,
                    'Namespace': namespace,
                    'FullName': f"{namespace}.{class_name}" if namespace else class_name,
                    'Properties': properties,
                    'IsCommand': class_name.endswith('Cmd'),
                    'IsEvent': class_name.endswith('Evt'),
                    'IsData': not (class_name.endswith('Cmd') or class_name.endswith('Evt')),
                    'IsObfuscated': is_obfuscated,
                    'Interfaces': cls.get('interfaces', []),
                    'MethodCount': len(cls.get('methods', [])),
                    'PropertyCount': len(properties_list),
                    'FieldCount': len(cls.get('fields', [])),
                    'ConstantCount': len(constants)
                }
                
                protobuf_messages.append(message_info)
            
            if is_obfuscated:
                obfuscated_classes.append({
                    'name': class_name,
                    'namespace': namespace,
                    'assembly': assembly_name,
                    'isProtocol': is_protocol_assembly
                })
            
            if is_protocol_assembly:
                protocol_classes.append({
                    'name': class_name,
                    'namespace': namespace,
                    'isObfuscated': is_obfuscated,
                    'isProtobuf': is_protobuf
                })
    
    print(f"Found {len(protobuf_messages)} protobuf messages")
    print(f"Found {len(obfuscated_classes)} obfuscated classes")
    print(f"Found {len(protocol_classes)} classes in Protocol assemblies")
    
    return protobuf_messages, obfuscated_classes, protocol_classes


def main():
    if len(sys.argv) < 2:
        print("Usage: python analyze_protobuf_messages.py <dump_json_path>")
        print("Example: python analyze_protobuf_messages.py Frida/dumps/dofus_native_dump_XXXX.json")
        sys.exit(1)
    
    dump_path = Path(sys.argv[1])
    if not dump_path.exists():
        print(f"Error: Dump file not found: {dump_path}")
        sys.exit(1)
    
    output_dir = dump_path.parent / "analysis"
    output_dir.mkdir(exist_ok=True)
    
    # Extract protobuf messages
    protobuf_messages, obfuscated_classes, protocol_classes = extract_protobuf_messages(dump_path)
    
    # Save protobuf messages (similar to message-registry.json format)
    messages_file = output_dir / "protobuf_messages.json"
    with open(messages_file, 'w', encoding='utf-8') as f:
        json.dump(protobuf_messages, f, indent=2, ensure_ascii=False)
    print(f"\n[+] Saved protobuf messages to: {messages_file}")
    
    # Save obfuscated classes analysis
    obfuscated_file = output_dir / "obfuscated_classes.json"
    with open(obfuscated_file, 'w', encoding='utf-8') as f:
        json.dump(obfuscated_classes, f, indent=2, ensure_ascii=False)
    print(f"[+] Saved obfuscated classes to: {obfuscated_file}")
    
    # Save protocol classes
    protocol_file = output_dir / "protocol_classes.json"
    with open(protocol_file, 'w', encoding='utf-8') as f:
        json.dump(protocol_classes, f, indent=2, ensure_ascii=False)
    print(f"[+] Saved protocol classes to: {protocol_file}")
    
    # Generate summary
    summary_file = output_dir / "protobuf_analysis_summary.md"
    with open(summary_file, 'w', encoding='utf-8') as f:
        f.write("# Protobuf Messages Analysis Summary\n\n")
        f.write(f"**Total Protobuf Messages:** {len(protobuf_messages)}\n\n")
        f.write(f"**Obfuscated Classes:** {len(obfuscated_classes)}\n\n")
        f.write(f"**Protocol Assembly Classes:** {len(protocol_classes)}\n\n")
        
        # Count by type
        commands = [m for m in protobuf_messages if m['IsCommand']]
        events = [m for m in protobuf_messages if m['IsEvent']]
        data = [m for m in protobuf_messages if m['IsData']]
        obfuscated_messages = [m for m in protobuf_messages if m['IsObfuscated']]
        
        f.write("## Message Types\n\n")
        f.write(f"- **Commands (Cmd):** {len(commands)}\n")
        f.write(f"- **Events (Evt):** {len(events)}\n")
        f.write(f"- **Data Messages:** {len(data)}\n")
        f.write(f"- **Obfuscated Messages:** {len(obfuscated_messages)}\n\n")
        
        # List some examples
        f.write("## Example Protobuf Messages (non-obfuscated)\n\n")
        non_obfuscated = [m for m in protobuf_messages[:20] if not m['IsObfuscated']]
        for msg in non_obfuscated[:10]:
            f.write(f"### {msg['TypeName']}\n")
            f.write(f"- Namespace: {msg['Namespace']}\n")
            f.write(f"- Properties: {len(msg['Properties'])}\n")
            if msg['Properties']:
                f.write("  Properties:\n")
                for prop in msg['Properties'][:5]:
                    field_num = prop.get('FieldNumber')
                    field_num_str = f" (Field #{field_num})" if field_num is not None else ""
                    f.write(f"    - {prop['Type']} {prop['Name']}{field_num_str}\n")
            f.write("\n")
    
    print(f"[+] Saved analysis summary to: {summary_file}")


if __name__ == "__main__":
    main()
