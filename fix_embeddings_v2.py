#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Fix embeddings initialization in app_notes.py - v2"""

# Read the file with UTF-8 encoding
with open('app_notes.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the section to replace
output_lines = []
skip_until = -1
replaced = False

for i, line in enumerate(lines):
    if skip_until > 0 and i < skip_until:
        continue  # Skip lines in the old block
    
    # Find the start of the problematic section
    if 'USE_LOCAL_EMBEDDINGS = os.getenv("USE_LOCAL_EMBEDDINGS"' in line and not replaced:
        # Replace the entire if/else block
        output_lines.append('print("🌐 [Embeddings] Sử dụng BGE Embeddings (Local)")\n')
        output_lines.append('embeddings = get_bge_embeddings()  # BGE-M3 local, nhanh hơn, miễn phí\n')
        
        # Find where the if/else block ends (look for next non-indented line or PostgreSQL comment)
        j = i + 1
        while j < len(lines):
            if 'PostgreSQL Initialization' in lines[j]:
                skip_until = j
                replaced = True
                break
            j += 1
    else:
        output_lines.append(line)

# Write back with UTF-8 encoding
with open('app_notes.py', 'w', encoding='utf-8') as f:
    f.writelines(output_lines)

if replaced:
    print("✅ Successfully replaced embeddings initialization")
else:
    print("❌ Could not find the section to replace")

