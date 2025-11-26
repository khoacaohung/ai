#!/usr/bin/env python3
"""
Ensure .files directory structure exists for Chainlit sessions
Run this before starting the app to create necessary directories
"""
import os
import json
from pathlib import Path

def ensure_files_directories():
    """Create .files directory and all session subdirectories from persistent sessions"""
    base_dir = Path("/home/itcaohung/AI NEW")
    files_dir = base_dir / ".files"
    sessions_dir = base_dir / "user_data" / "sessions"
    
    # Ensure base .files directory exists
    files_dir.mkdir(exist_ok=True)
    print(f"✓ Created {files_dir}")
    
    # Create .gitkeep
    gitkeep = files_dir / ".gitkeep"
    gitkeep.touch(exist_ok=True)
    print(f"✓ Created {gitkeep}")
    
    # Scan all session files for session IDs
    if sessions_dir.exists():
        session_ids = set()
        
        for json_file in sessions_dir.rglob("*.json"):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Extract session IDs from messages
                if isinstance(data, list):
                    for msg in data:
                        if isinstance(msg, dict):
                            # Check for elements that might reference .files
                            elements = msg.get('elements', [])
                            for elem in elements:
                                if isinstance(elem, dict) and 'path' in elem:
                                    path_str = elem['path']
                                    if '.files/' in path_str:
                                        # Extract UUID from path like .files/UUID/filename
                                        parts = path_str.split('.files/')
                                        if len(parts) > 1:
                                            uuid_part = parts[1].split('/')[0]
                                            session_ids.add(uuid_part)
                
                # Also check threadId field
                if isinstance(data, dict) and 'threadId' in data:
                    session_ids.add(data['threadId'])
                    
            except (json.JSONDecodeError, Exception) as e:
                print(f"⚠ Warning: Could not parse {json_file}: {e}")
                continue
        
        # Create directories for all found session IDs
        for session_id in session_ids:
            session_files_dir = files_dir / session_id
            session_files_dir.mkdir(exist_ok=True)
            print(f"✓ Created session directory: {session_files_dir}")
        
        print(f"\n✅ Total {len(session_ids)} session directories ensured")
    else:
        print(f"⚠ Sessions directory not found: {sessions_dir}")
    
    print(f"\n✅ .files directory structure ready!")

if __name__ == "__main__":
    ensure_files_directories()
