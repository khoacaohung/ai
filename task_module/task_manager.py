"""
Task Manager Module - PostgreSQL Version
Enhanced với Priority, Tags, Assignment
"""
import os
import sys
import json
from typing import List, Optional, Dict
from datetime import datetime

# Thêm parent directory vào path để import postgres_utils
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from postgres_utils import execute_query

# =========================================================
# TASK STATUS CONSTANTS
# =========================================================
TASK_STATUS_PENDING = "pending"                    # Task chưa được giao cho ai
TASK_STATUS_PENDING_ACCEPTANCE = "pending_acceptance"  # Đang chờ người nhận xác nhận
TASK_STATUS_IN_PROGRESS = "in_progress"            # Đã xác nhận, đang thực hiện
TASK_STATUS_COMPLETED = "completed"                # Hoàn thành

def get_all_users() -> List[Dict]:
    """Lấy danh sách tất cả users (email + name) từ SQLite (users.sqlite)"""
    import sqlite3
    
    # Path to SQLite users database
    db_path = os.path.join(BASE_DIR, "user_data", "users.sqlite")
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT email, name, is_active 
            FROM users 
            WHERE is_active = 1
            ORDER BY name, email
        """)
        
        results = cursor.fetchall()
        conn.close()
        
        users = []
        for row in results:
            users.append({
                'email': row['email'],
                'name': row['name'] or row['email'].split('@')[0]
            })
        
        return users
    except Exception as e:
        print(f"❌ [task_manager] Error getting users from SQLite: {e}")
        return []

def create_task(
    user_email: str,
    title: str,
    description: Optional[str] = None,
    due_date: datetime = None,
    priority: str = "medium",
    tags: List[str] = None,
    assigned_to: Optional[str] = None,
    assigned_by: Optional[str] = None,
    recurrence_rule: Optional[str] = None
) -> int:
    """Tạo task mới trong PostgreSQL
    
    Status logic:
    - Nếu có assigned_to (giao cho người khác): status = 'pending_acceptance'
    - Nếu không có assigned_to (task cho bản thân): status = 'pending'
    """
    tags_str = json.dumps(tags) if tags else None
    due_date_str = due_date.strftime('%d/%m/%Y %H:%M') if due_date else None
    
    # Xác định status dựa trên việc có giao cho ai không
    initial_status = TASK_STATUS_PENDING_ACCEPTANCE if assigned_to else TASK_STATUS_PENDING
    
    query = """
        INSERT INTO tasks 
        (user_email, title, description, due_date, priority, tags, assigned_to, assigned_by, recurrence_rule, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
    """
    
    result = execute_query(
        query,
        params=(user_email, title, description, due_date_str, priority, tags_str, assigned_to, assigned_by, recurrence_rule, initial_status),
        fetch=True
    )
    
    task_id = result[0]['id'] if result else None
    
    # Tự động tạo acknowledgment request cho mỗi người được giao
    if task_id and assigned_to:
        assigned_list = [email.strip() for email in assigned_to.split(',') if email.strip()]
        for email in assigned_list:
            create_acknowledgment_request(task_id, email)
            print(f"✅ [Task #{task_id}] Created acknowledgment request for {email}")
    
    # NEW: Schedule reminder if recurrence_rule has TYPE:REMIND
    if task_id and recurrence_rule and 'TYPE:REMIND' in recurrence_rule.upper() and due_date:
        try:
            # Import scheduler function from app.py
            import sys
            import os
            app_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if app_path not in sys.path:
                sys.path.insert(0, app_path)
            
            from app import _schedule_task_reminder
            
            job_id = _schedule_task_reminder(
                user_email=user_email or assigned_by,
                task_id=task_id,
                task_title=title,
                recurrence_rule=recurrence_rule,
                due_date=due_date
            )
            
            # Update task with scheduler_job_id
            if job_id:
                execute_query(
                    "UPDATE tasks SET scheduler_job_id = %s WHERE id = %s",
                    params=(job_id, task_id)
                )
                print(f"✅ [Task #{task_id}] Reminder scheduled: {job_id}")
        except Exception as e:
            print(f"⚠️ [Task #{task_id}] Failed to schedule reminder: {e}")
    
    return task_id

def get_tasks(
    user_email: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    assigned_to: Optional[str] = None,
    include_assigned_tasks: bool = True,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> List[Dict]:
    """Lấy danh sách tasks từ PostgreSQL"""
    query = "SELECT * FROM tasks WHERE 1=1"
    params = []
    
    if user_email:
        if include_assigned_tasks:
            query += " AND (user_email = %s OR assigned_to = %s)"
            params.extend([user_email, user_email])
        else:
            query += " AND user_email = %s"
            params.append(user_email)
    
    if status:
        query += " AND status = %s"
        params.append(status)
    
    if priority:
        query += " AND priority = %s"
        params.append(priority)
    
    if assigned_to:
        query += " AND assigned_to = %s"
        params.append(assigned_to)
    
    if start_date:
        query += " AND due_date >= %s"
        params.append(start_date)
    
    if end_date:
        query += " AND due_date <= %s"
        params.append(end_date)
    
    query += " ORDER BY due_date ASC NULLS LAST, created_at DESC"
    
    results = execute_query(query, params=tuple(params), fetch=True)
    
    tasks = []
    for row in results:
        task = dict(row)
        # Parse tags từ JSON
        if task.get('tags'):
            try:
                task['tags'] = json.loads(task['tags'])
            except:
                task['tags'] = []
        tasks.append(task)
    
    return tasks

def get_upcoming_tasks(user_email: str, limit: int = 5) -> List[Dict]:
    """Lấy các tasks sắp đến hạn"""
    query = """
        SELECT * FROM tasks
        WHERE (user_email = %s OR assigned_to = %s)
        AND status = 'pending'
        AND due_date IS NOT NULL
        AND to_timestamp(due_date, 'DD/MM/YYYY HH24:MI') >= NOW()
        ORDER BY to_timestamp(due_date, 'DD/MM/YYYY HH24:MI') ASC
        LIMIT %s
    """
    
    results = execute_query(query, params=(user_email, user_email, limit), fetch=True)
    
    tasks = []
    for row in results:
        task = dict(row)
        if task.get('tags'):
            try:
                task['tags'] = json.loads(task['tags'])
            except:
                task['tags'] = []
        tasks.append(task)
    
    return tasks

def get_task_by_id(task_id: int) -> Optional[Dict]:
    """Lấy 1 task theo ID"""
    query = "SELECT * FROM tasks WHERE id = %s"
    results = execute_query(query, params=(task_id,), fetch=True)
    
    if not results:
        return None
    
    task = dict(results[0])
    if task.get('tags'):
        try:
            task['tags'] = json.loads(task['tags'])
        except:
            task['tags'] = []
    
    return task

def update_task(
    task_id: int,
    user_email: str,
    title: Optional[str] = None,
    description: Optional[str] = None,
    due_date: Optional[datetime] = None,
    priority: Optional[str] = None,
    tags: Optional[List[str]] = None,
    assigned_to: Optional[str] = None,
    recurrence_rule: Optional[str] = None,
    status: Optional[str] = None
) -> bool:
    """Cập nhật task"""
    updates = []
    params = []
    
    if title is not None:
        updates.append("title = %s")
        params.append(title)
    
    if description is not None:
        updates.append("description = %s")
        params.append(description)
    
    if due_date is not None:
        updates.append("due_date = %s")
        # Handle both string and datetime object
        if isinstance(due_date, str):
            params.append(due_date)
        else:
            params.append(due_date.strftime('%d/%m/%Y %H:%M'))
    
    if priority is not None:
        updates.append("priority = %s")
        params.append(priority)
    
    if tags is not None:
        updates.append("tags = %s")
        params.append(json.dumps(tags))
    
    if assigned_to is not None:
        updates.append("assigned_to = %s")
        params.append(assigned_to)
    
    if recurrence_rule is not None:
        updates.append("recurrence_rule = %s")
        params.append(recurrence_rule)
    
    if status is not None:
        updates.append("status = %s")
        params.append(status)
    
    if not updates:
        return False
    
    updates.append("updated_at = NOW()")
    
    query = f"UPDATE tasks SET {', '.join(updates)} WHERE id = %s AND (user_email = %s OR assigned_by = %s OR assigned_to LIKE %s)"
    params.extend([task_id, user_email, user_email, f'%{user_email}%'])
    
    execute_query(query, params=tuple(params), fetch=False)
    return True

def complete_task(task_id: int, user_email: str) -> bool:
    """Đánh dấu task hoàn thành"""
    query = "UPDATE tasks SET status = 'completed', updated_at = NOW() WHERE id = %s AND (user_email = %s OR assigned_to = %s)"
    execute_query(query, params=(task_id, user_email, user_email), fetch=False)
    return True

def delete_task(task_id: int, user_email: str) -> bool:
    """Xóa task"""
    # Kiểm tra task có tồn tại trước
    check_query = "SELECT id FROM tasks WHERE id = %s AND (user_email = %s OR assigned_by = %s)"
    result = execute_query(check_query, params=(task_id, user_email, user_email), fetch=True)
    
    if not result:
        print(f"⚠️ [Task Manager] Task #{task_id} không tồn tại hoặc không thuộc về {user_email}")
        return False
    
    # Xóa task
    query = "DELETE FROM tasks WHERE id = %s AND (user_email = %s OR assigned_by = %s)"
    execute_query(query, params=(task_id, user_email, user_email), fetch=False)
    print(f"✅ [Task Manager] Đã xóa task #{task_id}")
    return True

def get_tasks_with_recurrence() -> List[Dict]:
    """Lấy tất cả tasks có recurrence rule"""
    query = """
        SELECT * FROM tasks
        WHERE recurrence_rule IS NOT NULL
        AND recurrence_rule != ''
        AND status = 'pending'
        ORDER BY due_date ASC
    """
    
    results = execute_query(query, fetch=True)
    
    tasks = []
    for row in results:
        task = dict(row)
        if task.get('tags'):
            try:
                task['tags'] = json.loads(task['tags'])
            except:
                task['tags'] = []
        tasks.append(task)
    
    return tasks

def get_overdue_tasks(user_email: Optional[str] = None) -> List[Dict]:
    """Lấy các tasks quá hạn"""
    query = """
        SELECT * FROM tasks
        WHERE status = 'pending'
        AND due_date IS NOT NULL
        AND to_timestamp(due_date, 'DD/MM/YYYY HH24:MI') < NOW()
    """
    params = []
    
    if user_email:
        query += " AND (user_email = %s OR assigned_to = %s)"
        params.extend([user_email, user_email])
    
    query += " ORDER BY due_date ASC"
    
    results = execute_query(query, params=tuple(params) if params else (), fetch=True)
    
    tasks = []
    for row in results:
        task = dict(row)
        if task.get('tags'):
            try:
                task['tags'] = json.loads(task['tags'])
            except:
                task['tags'] = []
        tasks.append(task)
    
    return tasks

def get_task_stats(user_email: str) -> Dict:
    """Thống kê tasks - Enhanced với pending_acceptance, in_progress, high_priority"""
    stats = {
        'total': 0,
        'pending': 0,
        'pending_acceptance': 0,  # NEW: đang chờ xác nhận
        'in_progress': 0,         # NEW: đang thực hiện
        'completed': 0,
        'overdue': 0,
        'high_priority': 0,       # NEW: ưu tiên cao (chưa hoàn thành)
        'by_priority': {'high': 0, 'medium': 0, 'low': 0}
    }
    
    # Total - tất cả tasks liên quan đến user
    query = "SELECT COUNT(*) as count FROM tasks WHERE (user_email = %s OR assigned_to LIKE %s)"
    result = execute_query(query, params=(user_email, f'%{user_email}%'), fetch=True)
    stats['total'] = result[0]['count'] if result else 0
    
    # Pending - task chưa giao ai, tự làm
    query = "SELECT COUNT(*) as count FROM tasks WHERE (user_email = %s OR assigned_to LIKE %s) AND status = 'pending'"
    result = execute_query(query, params=(user_email, f'%{user_email}%'), fetch=True)
    stats['pending'] = result[0]['count'] if result else 0
    
    # Pending Acceptance - đang chờ xác nhận
    query = "SELECT COUNT(*) as count FROM tasks WHERE (user_email = %s OR assigned_to LIKE %s) AND status = 'pending_acceptance'"
    result = execute_query(query, params=(user_email, f'%{user_email}%'), fetch=True)
    stats['pending_acceptance'] = result[0]['count'] if result else 0
    
    # In Progress - đang thực hiện
    query = "SELECT COUNT(*) as count FROM tasks WHERE (user_email = %s OR assigned_to LIKE %s) AND status = 'in_progress'"
    result = execute_query(query, params=(user_email, f'%{user_email}%'), fetch=True)
    stats['in_progress'] = result[0]['count'] if result else 0
    
    # Completed
    query = "SELECT COUNT(*) as count FROM tasks WHERE (user_email = %s OR assigned_to LIKE %s) AND status = 'completed'"
    result = execute_query(query, params=(user_email, f'%{user_email}%'), fetch=True)
    stats['completed'] = result[0]['count'] if result else 0
    
    # Overdue - quá hạn (bao gồm pending, pending_acceptance, in_progress)
    query = """SELECT COUNT(*) as count FROM tasks 
               WHERE (user_email = %s OR assigned_to LIKE %s) 
               AND status IN ('pending', 'pending_acceptance', 'in_progress') 
               AND due_date IS NOT NULL 
               AND to_timestamp(due_date, 'DD/MM/YYYY HH24:MI') < NOW()"""
    result = execute_query(query, params=(user_email, f'%{user_email}%'), fetch=True)
    stats['overdue'] = result[0]['count'] if result else 0
    
    # High Priority - ưu tiên cao chưa hoàn thành
    query = """SELECT COUNT(*) as count FROM tasks 
               WHERE (user_email = %s OR assigned_to LIKE %s) 
               AND priority = 'high' 
               AND status != 'completed'"""
    result = execute_query(query, params=(user_email, f'%{user_email}%'), fetch=True)
    stats['high_priority'] = result[0]['count'] if result else 0
    
    # By priority - chỉ tính task chưa hoàn thành
    for priority in ['high', 'medium', 'low']:
        query = """SELECT COUNT(*) as count FROM tasks 
                   WHERE (user_email = %s OR assigned_to LIKE %s) 
                   AND priority = %s 
                   AND status != 'completed'"""
        result = execute_query(query, params=(user_email, f'%{user_email}%', priority), fetch=True)
        stats['by_priority'][priority] = result[0]['count'] if result else 0
    
    return stats

# Không cần migrate_task_schema cho PostgreSQL - đã tạo table rồi
def migrate_task_schema():
    """No-op - table đã được tạo trong PostgreSQL"""
    pass

# =========================================================
# TASK ACKNOWLEDGMENTS - Xác nhận nhận task
# =========================================================

def create_acknowledgment_request(task_id: int, user_email: str) -> bool:
    """
    Tạo yêu cầu xác nhận nhận task cho user.
    Returns True if created successfully.
    """
    try:
        execute_query(
            """
            INSERT INTO task_acknowledgments (task_id, user_email, acknowledged)
            VALUES (%s, %s, FALSE)
            ON CONFLICT (task_id, user_email) DO NOTHING
            """,
            params=(task_id, user_email)
        )
        return True
    except Exception as e:
        print(f"❌ [Task Ack] Error creating acknowledgment: {e}")
        return False

def acknowledge_task(task_id: int, user_email: str) -> bool:
    """
    User xác nhận nhận task.
    - Cập nhật task_acknowledgments
    - Cập nhật task status từ 'pending_acceptance' sang 'in_progress'
    Returns True if acknowledged successfully.
    """
    try:
        # 1. Cập nhật acknowledgment
        execute_query(
            """
            UPDATE task_acknowledgments
            SET acknowledged = TRUE, acknowledged_at = NOW()
            WHERE task_id = %s AND user_email = %s
            """,
            params=(task_id, user_email)
        )
        
        # 2. Cập nhật task status sang 'in_progress'
        # CHỈ update nếu status đang là 'pending_acceptance'
        execute_query(
            """
            UPDATE tasks
            SET status = %s, updated_at = NOW()
            WHERE id = %s AND status = %s
            """,
            params=(TASK_STATUS_IN_PROGRESS, task_id, TASK_STATUS_PENDING_ACCEPTANCE)
        )
        
        print(f"✅ [Task #{task_id}] User {user_email} acknowledged → Status changed to in_progress")
        return True
    except Exception as e:
        print(f"❌ [Task Ack] Error acknowledging task: {e}")
        return False

def get_acknowledgment_status(task_id: int) -> List[Dict]:
    """
    Lấy trạng thái xác nhận của tất cả users được giao task.
    Returns list of {user_email, acknowledged, acknowledged_at}
    """
    try:
        rows = execute_query(
            """
            SELECT user_email, acknowledged, acknowledged_at
            FROM task_acknowledgments
            WHERE task_id = %s
            ORDER BY user_email
            """,
            params=(task_id,),
            fetch=True
        )
        return [dict(row) for row in rows] if rows else []
    except Exception as e:
        print(f"❌ [Task Ack] Error getting acknowledgment status: {e}")
        return []

def remove_acknowledgment_requests(task_id: int, user_emails: List[str]) -> None:
    """Xóa yêu cầu xác nhận cho các user không còn được giao task."""
    if not user_emails:
        return

    cleaned_emails = [email.strip() for email in user_emails if email and email.strip()]
    if not cleaned_emails:
        return

    try:
        placeholders = ','.join(['%s'] * len(cleaned_emails))
        query = f"DELETE FROM task_acknowledgments WHERE task_id = %s AND user_email IN ({placeholders})"
        params = tuple([task_id, *cleaned_emails])
        execute_query(query, params=params, fetch=False)
        print(f"🗑️ [Task Ack] Removed acknowledgment requests for task #{task_id}: {cleaned_emails}")
    except Exception as e:
        print(f"❌ [Task Ack] Error removing acknowledgment requests: {e}")

def get_pending_acknowledgments(user_email: str) -> List[Dict]:
    """
    Lấy danh sách tasks chưa xác nhận của user.
    Returns list of tasks with acknowledgment info.
    """
    try:
        rows = execute_query(
            """
            SELECT t.*, ta.acknowledged, ta.created_at as ack_created_at
            FROM tasks t
            INNER JOIN task_acknowledgments ta ON t.id = ta.task_id
            WHERE ta.user_email = %s AND ta.acknowledged = FALSE
            ORDER BY t.due_date ASC
            """,
            params=(user_email,),
            fetch=True
        )
        
        tasks = []
        for row in rows:
            task = dict(row)
            if task.get('tags'):
                try:
                    task['tags'] = json.loads(task['tags'])
                except:
                    task['tags'] = []
            tasks.append(task)
        
        return tasks
    except Exception as e:
        print(f"❌ [Task Ack] Error getting pending acknowledgments: {e}")
        return []


def get_tasks_pending_acceptance_for_user(user_email: str) -> List[Dict]:
    """
    Lấy danh sách tasks đang chờ user này xác nhận.
    Dùng khi user login để kiểm tra có task mới được giao không.
    
    Returns:
        List of tasks with status='pending_acceptance' where user is in assigned_to
    """
    try:
        # Query tasks where:
        # 1. User is in assigned_to list
        # 2. Task status is 'pending_acceptance'
        # 3. User chưa acknowledge
        rows = execute_query(
            """
            SELECT t.*, ta.acknowledged, ta.created_at as ack_created_at
            FROM tasks t
            LEFT JOIN task_acknowledgments ta ON t.id = ta.task_id AND ta.user_email = %s
            WHERE t.status = %s
              AND t.assigned_to LIKE %s
              AND (ta.acknowledged IS NULL OR ta.acknowledged = FALSE)
            ORDER BY t.created_at DESC
            """,
            params=(user_email, TASK_STATUS_PENDING_ACCEPTANCE, f'%{user_email}%'),
            fetch=True
        )
        
        tasks = []
        for row in rows:
            task = dict(row)
            if task.get('tags'):
                try:
                    task['tags'] = json.loads(task['tags'])
                except:
                    task['tags'] = []
            # Add acknowledgment status
            task['needs_acceptance'] = True
            tasks.append(task)
        
        return tasks
    except Exception as e:
        print(f"❌ [Task Manager] Error getting pending acceptance tasks: {e}")
        return []


def get_tasks_with_acknowledgment_status(user_email: str) -> List[Dict]:
    """
    Lấy tất cả tasks của user kèm theo acknowledgment status.
    Dùng cho TaskGrid để hiển thị đúng action buttons.
    """
    try:
        # Lấy tất cả tasks liên quan đến user
        tasks = get_tasks(user_email=user_email, include_assigned_tasks=True)
        
        for task in tasks:
            task_id = task.get('id')
            
            # Lấy acknowledgment status cho task này
            ack_status = get_acknowledgment_status(task_id)
            task['acknowledgments'] = ack_status
            
            # Kiểm tra xem user hiện tại đã acknowledge chưa
            user_ack = next((a for a in ack_status if a['user_email'] == user_email), None)
            
            # Logic đúng:
            # - Nếu task KHÔNG assigned cho user này (task của người khác/tự tạo) → user_acknowledged = True (không cần xác nhận)
            # - Nếu task assigned cho user này VÀ có ack record → lấy giá trị acknowledged
            # - Nếu task assigned cho user này NHƯNG chưa có ack record → user_acknowledged = False
            assigned_to = task.get('assigned_to', '')
            is_assigned_to_me = assigned_to and user_email in assigned_to
            
            if is_assigned_to_me:
                # User được giao task → Check acknowledgment
                task['user_acknowledged'] = user_ack.get('acknowledged', False) if user_ack else False
            else:
                # User KHÔNG được giao task (creator hoặc xem task khác) → True (không cần xác nhận)
                task['user_acknowledged'] = True
            
            # Xác định action cần làm
            if task.get('status') == TASK_STATUS_PENDING_ACCEPTANCE:
                if not task['user_acknowledged']:
                    task['pending_action'] = 'accept'  # Cần xác nhận
                else:
                    task['pending_action'] = None
            elif task.get('status') == TASK_STATUS_IN_PROGRESS:
                task['pending_action'] = 'complete'  # Cần hoàn thành
            else:
                task['pending_action'] = None
        
        return tasks
    except Exception as e:
        print(f"❌ [Task Manager] Error getting tasks with ack status: {e}")
        return []
