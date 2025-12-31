#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/itcaohung/AI NEW')

from task_module import task_manager as tm

print("Testing task_manager functions...")

# Test get_task_by_id
print("\n1. Testing get_task_by_id(13)...")
try:
    task = tm.get_task_by_id(13)
    print(f"✅ Success: {task}")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

# Test get_acknowledgment_status
print("\n2. Testing get_acknowledgment_status(13)...")
try:
    acks = tm.get_acknowledgment_status(13)
    print(f"✅ Success: {acks}")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

print("\nDone!")
