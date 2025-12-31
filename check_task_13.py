import sys
sys.path.insert(0, '/home/itcaohung/AI NEW')
from task_module import task_manager as tm

print("Checking task 13...")
task = tm.get_task_by_id(13)
if task:
    print(f"ID: {task['id']}")
    print(f"Title: {task['title']}")
    print(f"Recurrence Rule (Database Value): '{task.get('recurrence_rule')}'")
else:
    print("Task 13 not found")
