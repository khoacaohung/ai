"""
Task Notification Manager Module
================================
Quản lý notifications cho tasks - Queue, Dispatch, Poller

Di chuyển từ app.py để quản lý notifications cho tasks
"""
import os
import sqlite3
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

# =========================================================
# GLOBAL VARIABLES (sẽ được inject từ app.py)
# =========================================================
TASK_ACK_STATUS: Dict[str, bool] = {}
ACTIVE_SESSION_QUEUES: Dict[str, List[asyncio.Queue]] = {}

# Path constants - Điều chỉnh cho thư mục task_module
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Lên 1 cấp
USER_DATA_ROOT = os.path.join(BASE_DIR, "user_data")
USERS_DB_FILE = os.path.join(USER_DATA_ROOT, "users.sqlite")


def set_global_refs(session_queues: dict):
    """
    Inject global references từ app.py
    Gọi hàm này từ app.py sau khi import module
    
    Args:
        session_queues: Dict ACTIVE_SESSION_QUEUES từ app.py
    """
    global ACTIVE_SESSION_QUEUES
    ACTIVE_SESSION_QUEUES = session_queues


# =========================================================
# TASK_ACK_STATUS PUBLIC API
# =========================================================

def get_task_ack_status(user_email: str, task_id: int) -> bool:
    """
    Kiểm tra xem task đã được acknowledge chưa.
    
    Args:
        user_email: Email của user
        task_id: ID của task
        
    Returns:
        True nếu đã acknowledge, False nếu chưa
    """
    ack_key = f"{user_email.lower()}:{task_id}"
    return TASK_ACK_STATUS.get(ack_key, False)


def set_task_ack_status(user_email: str, task_id: int, acked: bool = True):
    """
    Đánh dấu task là đã/chưa acknowledge.
    
    Args:
        user_email: Email của user
        task_id: ID của task
        acked: True nếu acknowledge, False nếu reset
    """
    ack_key = f"{user_email.lower()}:{task_id}"
    TASK_ACK_STATUS[ack_key] = acked
    print(f"{'✅' if acked else '❌'} [Task ACK] {user_email}:{task_id} = {acked}")


def clear_task_ack_status(user_email: str, task_id: int):
    """
    Xóa acknowledgment status của task.
    
    Args:
        user_email: Email của user
        task_id: ID của task
    """
    ack_key = f"{user_email.lower()}:{task_id}"
    if ack_key in TASK_ACK_STATUS:
        del TASK_ACK_STATUS[ack_key]
        print(f"🗑️ [Task ACK] Cleared {user_email}:{task_id}")


# =========================================================
# NOTIFICATION QUEUE FUNCTIONS
# =========================================================

def fetch_pending_task_notifications_sync(user_email: str) -> List[Dict[str, Any]]:
    """Lấy danh sách notifications chưa gửi cho user từ SQLite."""
    if not user_email:
        return []

    conn = sqlite3.connect(USERS_DB_FILE)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, user_email, task_id, task_title, task_description, notification_type, created_at
            FROM notification_queue
            WHERE sent = 0 AND LOWER(user_email) = ?
            ORDER BY created_at ASC
            LIMIT 200
            """,
            (user_email.lower(),)
        )
        rows = cursor.fetchall()
        return [dict(row) for row in rows] if rows else []
    except Exception as e:
        print(f"❌ [Task Notification] Error fetching pending rows: {e}")
        return []
    finally:
        conn.close()


def mark_notifications_sent_sync(notification_ids: List[int]):
    """Đánh dấu các notifications đã gửi."""
    if not notification_ids:
        return

    conn = sqlite3.connect(USERS_DB_FILE)
    try:
        cursor = conn.cursor()
        placeholders = ",".join(["?"] * len(notification_ids))
        cursor.execute(
            f"UPDATE notification_queue SET sent = 1 WHERE id IN ({placeholders})",
            notification_ids
        )
        conn.commit()
    except Exception as e:
        print(f"❌ [Task Notification] Error marking sent: {e}")
    finally:
        conn.close()


def mark_notifications_sent_by_task_sync(user_email: str, task_id: int):
    """Đánh dấu tất cả notifications của 1 task là đã gửi."""
    if not user_email or task_id is None:
        return

    conn = sqlite3.connect(USERS_DB_FILE)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE notification_queue SET sent = 1 WHERE LOWER(user_email) = ? AND task_id = ?",
            (user_email.lower(), task_id)
        )
        conn.commit()
    except Exception as e:
        print(f"❌ [Task Notification] Error marking sent by task: {e}")
    finally:
        conn.close()


async def dispatch_task_notification(notif: Dict[str, Any], queues_for_user: List[asyncio.Queue]) -> str:
    """
    Gửi 1 bản ghi notification cho tất cả queue của user.

    Args:
        notif: Dict chứa thông tin notification
        queues_for_user: List các asyncio.Queue của user

    Returns:
        "sent" nếu đã gửi thành công,
        "acked" nếu task đã được xác nhận và không cần gửi,
        "queued" nếu user offline (không có queue),
        "failed" nếu gửi thất bại.
    """
    if not notif:
        return "failed"

    user_email = (notif.get("user_email") or "").lower()
    task_id = notif.get("task_id")

    if not user_email or task_id is None:
        return "failed"

    ack_key = f"{user_email}:{task_id}"
    if TASK_ACK_STATUS.get(ack_key):
        print(f"⏭️ [Task Notification] Task #{task_id} already acked by {user_email}")
        return "acked"

    if not queues_for_user:
        return "queued"

    notification_type = notif.get("notification_type")
    task_title = notif.get("task_title")
    task_description = notif.get("task_description")
    created_at = notif.get("created_at")

    actions = None
    if notification_type == "REMIND":
        icon = "⏰🔔"
        title_text = "ĐÃ ĐẾN GIỜ"
        content = f"{icon} **{title_text}: {task_title}**\n\n"
        if task_description:
            content += f"_{task_description}_\n\n"
        content += f"⏰ _Thời gian: {created_at}_"
    elif notification_type == "REPEAT":
        icon = "⏰🔁"
        title_text = "ĐÃ ĐẾN GIỜ (Lặp lại)"
        content = f"{icon} **{title_text}: {task_title}**\n\n"
        if task_description:
            content += f"_{task_description}_\n\n"
        content += f"⏰ _Thời gian: {created_at}_"
    elif notification_type == "ASSIGNED":
        icon = "📋👤"
        content = f"{icon} **Bạn được giao công việc mới**\n\n"
        content += f"📋 **{task_title}**\n"
        if task_description:
            content += f"_{task_description}_\n\n"
        content += "✅ _Vui lòng xác nhận nhận task_"
        actions = [
            {
                "name": "ack_task",
                "label": "✅ Xác nhận nhận task",
                "payload": {"action": "acknowledge_task", "task_id": task_id}
            }
        ]
    else:
        icon = "📬"
        content = f"{icon} **{task_title}**\n\n"
        if task_description:
            content += f"_{task_description}_"

    msg_data = {
        "target_user_id": user_email,
        "author": "Hệ thống",
        "content": content,
        "actions": actions
    }

    sent_any = False
    for queue in list(queues_for_user):
        try:
            await queue.put(msg_data)
            sent_any = True
        except Exception as e:
            print(f"❌ [Task Notification] Error sending to queue: {e}")

    if sent_any:
        print(f"✅ [Task Notification] Sent notification for task #{task_id} to {user_email}")
        return "sent"

    return "failed"


async def deliver_pending_task_notifications(user_email: str) -> int:
    """
    Gửi lại thông báo task khi user đăng nhập, tránh spam nhiều bản ghi.
    
    Args:
        user_email: Email của user cần gửi notifications
        
    Returns:
        Số lượng notifications đã gửi thành công
    """
    user_key = (user_email or "").lower()
    if not user_key:
        return 0

    pending = await asyncio.to_thread(fetch_pending_task_notifications_sync, user_key)
    if not pending:
        return 0

    queues = ACTIVE_SESSION_QUEUES.get(user_key, [])
    if not queues:
        return 0

    # Gom theo task và chỉ giữ thông báo mới nhất để tránh gửi trùng lặp
    grouped: Dict[Any, List[Dict[str, Any]]] = {}
    for notif in pending:
        task_id = notif.get("task_id")
        if task_id is None:
            key = ("__generic__", notif.get("id"))
        else:
            key = task_id
        grouped.setdefault(key, []).append(notif)

    selected: List[Dict[str, Any]] = []
    suppress_ids: List[int] = []

    for key, items in grouped.items():
        items.sort(key=lambda n: n.get("created_at") or "", reverse=True)
        selected.append(items[0])
        for extra in items[1:]:
            extra_id = extra.get("id")
            if extra_id is not None:
                suppress_ids.append(extra_id)

    # Sắp xếp lại theo thời gian để user xem dễ hơn
    selected.sort(key=lambda n: n.get("created_at") or "")

    sent_ids: List[int] = []
    delivered = 0

    for notif in selected:
        status = await dispatch_task_notification(notif, queues)
        if status in ("sent", "acked"):
            notif_id = notif.get("id")
            if notif_id is not None:
                sent_ids.append(notif_id)
            delivered += 1

    # Mark as sent
    if sent_ids:
        await asyncio.to_thread(mark_notifications_sent_sync, sent_ids)
    if suppress_ids:
        await asyncio.to_thread(mark_notifications_sent_sync, suppress_ids)

    return delivered


async def task_notification_poller():
    """
    HÀM TASK NOTIFICATION POLLER - Đọc notification_queue và gửi đến users.
    Chạy 1 lần duy nhất cho toàn hệ thống (background task).
    """
    print("✅ [Task Notification] Task Notification Poller đã khởi động.")
    
    # Path to user database containing notification_queue
    user_db_path = USERS_DB_FILE
    
    # Track notifications đã log "queued" để tránh spam log
    _logged_queued = set()
    
    # Initialize notification_queue table if not exists
    try:
        conn = sqlite3.connect(user_db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notification_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                task_id INTEGER NOT NULL,
                task_title TEXT NOT NULL,
                task_description TEXT,
                notification_type TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                sent INTEGER DEFAULT 0
            )
        """)
        conn.commit()
        conn.close()
        print("✅ [Task Notification] notification_queue table initialized.")
    except Exception as e:
        print(f"❌ [Task Notification] Error initializing table: {e}")
    
    while True:
        try:
            await asyncio.sleep(5)  # Poll every 5 seconds
            
            # Query pending notifications
            conn = sqlite3.connect(user_db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id, user_email, task_id, task_title, task_description, notification_type, created_at
                FROM notification_queue
                WHERE sent = 0
                ORDER BY created_at ASC
                LIMIT 50
            """)
            
            notifications = cursor.fetchall()
            
            if notifications:
                # Chỉ log tổng số nếu có notification mới (chưa từng log)
                new_count = sum(1 for n in notifications if n['id'] not in _logged_queued)
                if new_count > 0:
                    print(f"[Task Notification] Found {new_count} new pending notifications.")
            
            for notif in notifications:
                notif_id = notif['id']
                notif_dict = dict(notif)
                user_email = (notif_dict.get('user_email') or '').lower()

                queues_for_user = ACTIVE_SESSION_QUEUES.get(user_email, [])
                status = await dispatch_task_notification(notif_dict, queues_for_user)

                if status == "sent":
                    cursor.execute("UPDATE notification_queue SET sent = 1 WHERE id = ?", (notif_id,))
                    conn.commit()
                    print(f"✅ [Task Notification] Notification #{notif_id} marked as sent.")
                    _logged_queued.discard(notif_id)
                elif status == "acked":
                    cursor.execute("UPDATE notification_queue SET sent = 1 WHERE id = ?", (notif_id,))
                    conn.commit()
                    print(f"⏭️ [Task Notification] Task #{notif_dict.get('task_id')} đã ACK bởi {user_email}, bỏ qua notification #{notif_id}")
                    _logged_queued.discard(notif_id)
                elif status == "queued":
                    # Chỉ log lần đầu tiên
                    if notif_id not in _logged_queued:
                        print(f"⏳ [Task Notification] User {user_email} not online, notification #{notif_id} queued (will retry on login).")
                        _logged_queued.add(notif_id)
                else:
                    print(f"⚠️ [Task Notification] Could not deliver notification #{notif_id} (status={status}).")
            
            conn.close()
            
        except asyncio.CancelledError:
            print("[Task Notification] Đã dừng.")
            break
        except Exception as e:
            print(f"[Task Notification/ERROR] Bị lỗi: {e}")
            await asyncio.sleep(2)


def queue_task_notification(
    user_email: str,
    task_id: int,
    task_title: str,
    task_description: Optional[str] = None,
    notification_type: str = "REMIND"
) -> bool:
    """
    Thêm notification vào queue để gửi sau.
    
    Args:
        user_email: Email người nhận
        task_id: ID của task
        task_title: Tiêu đề task
        task_description: Mô tả task (optional)
        notification_type: "REMIND", "REPEAT", "ASSIGNED", "OVERDUE"
        
    Returns:
        True nếu thành công, False nếu thất bại
    """
    if not user_email or not task_id or not task_title:
        return False
    
    try:
        conn = sqlite3.connect(USERS_DB_FILE)
        cursor = conn.cursor()
        
        # Ensure table exists
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notification_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                task_id INTEGER NOT NULL,
                task_title TEXT NOT NULL,
                task_description TEXT,
                notification_type TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                sent INTEGER DEFAULT 0
            )
        """)
        
        cursor.execute(
            """
            INSERT INTO notification_queue (user_email, task_id, task_title, task_description, notification_type)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_email.lower(), task_id, task_title, task_description, notification_type)
        )
        conn.commit()
        conn.close()
        
        print(f"✅ [Task Notification] Queued {notification_type} for task #{task_id} to {user_email}")
        return True
        
    except Exception as e:
        print(f"❌ [Task Notification] Error queuing notification: {e}")
        return False
