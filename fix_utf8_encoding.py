"""
Script tự động fix UTF-8 encoding trong app_notes.py
"""
import re

def fix_utf8_encoding():
    file_path = r"i:\AI\app_notes.py"
    
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    # Backup
    with open(file_path + ".bak", "w", encoding="utf-8") as f:
        f.write(content)
    
    replacements = [
        # Fix: all_ids = raw_data.get("ids", [])
        (
            r'(\s+)all_ids = raw_data\.get\("ids", \[\]\)',
            r'\1all_ids = decode_utf8_safe(raw_data.get("ids", []))'
        ),
        # Fix: all_docs = raw_data.get("documents", [])
        (
            r'(\s+)all_docs = raw_data\.get\("documents", \[\]\)',
            r'\1all_docs = decode_utf8_safe(raw_data.get("documents", []))'
        ),
        # Fix: ids_list = raw_data.get("ids", [])
        (
            r'(\s+)ids_list = raw_data\.get\("ids", \[\]\)',
            r'\1ids_list = decode_utf8_safe(raw_data.get("ids", []))'
        ),
        # Fix: docs_list = raw_data.get("documents", [])
        (
            r'(\s+)docs_list = raw_data\.get\("documents", \[\]\)',
            r'\1docs_list = decode_utf8_safe(raw_data.get("documents", []))'
        ),
        # Fix: metas_list = raw_data.get("metadatas", [])
        (
            r'(\s+)metas_list = raw_data\.get\("metadatas", \[\]\)',
            r'\1metas_list = decode_utf8_safe(raw_data.get("metadatas", []))'
        ),
        # Fix: docs_arr = results.get("documents", [])
        (
            r'(\s+)docs_arr = results\.get\("documents", \[\]\)',
            r'\1docs_arr = decode_utf8_safe(results.get("documents", []))'
        ),
        # Fix: metas_arr = results.get("metadatas", [])
        (
            r'(\s+)metas_arr = results\.get\("metadatas", \[\]\)',
            r'\1metas_arr = decode_utf8_safe(results.get("metadatas", []))'
        ),
        # Fix: chunk_ids = chunks_data.get("ids", [])
        (
            r'(\s+)chunk_ids = chunks_data\.get\("ids", \[\]\)',
            r'\1chunk_ids = decode_utf8_safe(chunks_data.get("ids", []))'
        ),
        # Fix: chunk_docs = chunks_data.get("documents", [])
        (
            r'(\s+)chunk_docs = chunks_data\.get\("documents", \[\]\)',
            r'\1chunk_docs = decode_utf8_safe(chunks_data.get("documents", []))'
        ),
        # Fix: chunk_metas = chunks_data.get("metadatas", [])
        (
            r'(\s+)chunk_metas = chunks_data\.get\("metadatas", \[\]\)',
            r'\1chunk_metas = decode_utf8_safe(chunks_data.get("metadatas", []))'
        ),
        # Fix: parent_meta = parent_data["metadatas"][0]
        (
            r'(\s+)parent_meta = parent_data\["metadatas"\]\[0\]',
            r'\1parent_meta = decode_utf8_safe(parent_data["metadatas"][0])'
        ),
        # Fix: p_metas = parent_data.get("metadatas", [])
        (
            r'(\s+)p_metas = parent_data\.get\("metadatas", \[\]\)',
            r'\1p_metas = decode_utf8_safe(parent_data.get("metadatas", []))'
        ),
        # Fix JSON dumps without ensure_ascii=False
        (
            r"json\.dumps\(tasks\)(?!')",
            r"json.dumps(tasks, ensure_ascii=False)"
        ),
        (
            r"json\.dumps\(task\)(?!')",
            r"json.dumps(task, ensure_ascii=False)"
        ),
    ]
    
    modified = False
    for pattern, replacement in replacements:
        new_content = re.sub(pattern, replacement, content)
        if new_content != content:
            content = new_content
            modified = True
            print(f"✅ Applied: {pattern[:50]}...")
    
    if modified:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"\n✅ File updated: {file_path}")
        print(f"💾 Backup saved: {file_path}.bak")
    else:
        print("ℹ️ No changes needed")

if __name__ == "__main__":
    fix_utf8_encoding()
