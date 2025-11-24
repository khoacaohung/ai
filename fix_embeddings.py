#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Fix embeddings initialization in app_notes.py"""

import re

# Read the file with UTF-8 encoding
with open('app_notes.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find and replace the problematic section
old_pattern = r'''# 🚀 EMBEDDINGS OPTIMIZATION 🚀
# Fix: Tránh PyTorch circular import bằng cách dùng OpenAI với cache

USE_LOCAL_EMBEDDINGS = os\.getenv\("USE_LOCAL_EMBEDDINGS", "false"\)\.lower\(\) == "true"

if USE_LOCAL_EMBEDDINGS:
    # ⚠️ LOCAL EMBEDDINGS BỊ LỖI CIRCULAR IMPORT \(PyTorch\)
    # Tạm thời disable, sẽ dùng giải pháp khác
    print\("⚠️ \[Embeddings\] Local embeddings tạm thời disable \(PyTorch conflict\)"\)
    print\("🌐 \[Embeddings\] Fallback sang OpenAI Embeddings với cache"\)
    embeddings = get_bge_embeddings\(\)  # BGE-M3 local, nhanh hơn, miễn phí
else:
    print\("🌐 \[Embeddings\] Sử dụng OpenAI Embeddings \(API\)"\)
    embeddings = get_bge_embeddings\(\)  # BGE-M3 local, nhanh hơn, miễn phí'''

new_text = '''# 🚀 EMBEDDINGS OPTIMIZATION 🚀
# Always use BGE-M3 (local, fast, free)

print("🌐 [Embeddings] Sử dụng BGE Embeddings (Local)")
embeddings = get_bge_embeddings()  # BGE-M3 local, nhanh hơn, miễn phí'''

# Try to replace
if re.search(old_pattern, content, re.MULTILINE):
    content = re.sub(old_pattern, new_text, content, flags=re.MULTILINE)
    print("✅ Found and replaced with regex")
else:
    # Fallback: simple string replacement
    old_simple = '''USE_LOCAL_EMBEDDINGS = os.getenv("USE_LOCAL_EMBEDDINGS", "false").lower() == "true"

if USE_LOCAL_EMBEDDINGS:
    # ⚠️ LOCAL EMBEDDINGS BỊ LỖI CIRCULAR IMPORT (PyTorch)
    # Tạm thời disable, sẽ dùng giải pháp khác
    print("⚠️ [Embeddings] Local embeddings tạm thời disable (PyTorch conflict)")
    print("🌐 [Embeddings] Fallback sang OpenAI Embeddings với cache")
    embeddings = get_bge_embeddings()  # BGE-M3 local, nhanh hơn, miễn phí
else:
    print("🌐 [Embeddings] Sử dụng OpenAI Embeddings (API)")
    embeddings = get_bge_embeddings()  # BGE-M3 local, nhanh hơn, miễn phí'''
    
    new_simple = '''print("🌐 [Embeddings] Sử dụng BGE Embeddings (Local)")
embeddings = get_bge_embeddings()  # BGE-M3 local, nhanh hơn, miễn phí'''
    
    if old_simple in content:
        content = content.replace(old_simple, new_simple)
        print("✅ Found and replaced with simple string match")
    else:
        print("❌ Could not find the text to replace")
        print("Searching for USE_LOCAL_EMBEDDINGS...")
        if 'USE_LOCAL_EMBEDDINGS' in content:
            print("✅ Found USE_LOCAL_EMBEDDINGS in file")
            # Find the line number
            lines = content.split('\n')
            for i, line in enumerate(lines, 1):
                if 'USE_LOCAL_EMBEDDINGS' in line:
                    print(f"   Line {i}: {line[:80]}")
        else:
            print("❌ USE_LOCAL_EMBEDDINGS not found")

# Write back with UTF-8 encoding
with open('app_notes.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("✅ File updated successfully")

