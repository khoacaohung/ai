# api_server.py
# Mini HTTP API Server để xử lý DELETE/EDIT từ CustomElements
# Chạy song song với Chainlit trên port config từ .env

from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import sqlite3
import logging
from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.date import DateTrigger
import pytz
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)  # Cho phép CORS để CustomElement có thể gọi

# Port configuration from .env
API_SERVER_PORT = int(os.getenv("API_SERVER_PORT", "8001"))

# APScheduler instance
SCHEDULER = None
VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")

def init_scheduler():
    """Khởi tạo scheduler nếu chưa có"""
    global SCHEDULER
    if SCHEDULER is None:
        SCHEDULER = BackgroundScheduler(timezone=VN_TZ)
        SCHEDULER.start()
        print("✅ [API] Scheduler started")

# Cấu hình (phải giống app.py)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_FILES_DIR = os.path.join(BASE_DIR, "public", "files")

def get_vectorstore_connection():
    """Kết nối tới ChromaDB (SQLite backend)"""
    # Sửa đường dẫn này cho đúng với cấu trúc của bạn
    db_path = os.path.join(BASE_DIR, "user_data", "shared_vector_db", "chroma.sqlite3")
    return sqlite3.connect(db_path)

def send_assignment_notification(task_id, task_title, task_description, assigned_emails, assigned_by_email):
    """
    Gửi notification cho users được giao task VÀ tạo yêu cầu xác nhận
    
    Args:
        task_id: ID của task
        task_title: Tiêu đề task
        task_description: Mô tả task
        assigned_emails: List email của users được giao (comma-separated string hoặc list)
        assigned_by_email: Email người giao task
    """
    if not assigned_emails:
        return
    
    try:
        # Parse assigned_emails
        if isinstance(assigned_emails, str):
            emails = [e.strip() for e in assigned_emails.split(',') if e.strip()]
        else:
            emails = assigned_emails
        
        if not emails:
            return
        
        conn = sqlite3.connect(os.path.join(BASE_DIR, "user_data", "users.sqlite"))
        cursor = conn.cursor()
        
        # Tạo bảng notification_queue nếu chưa có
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
        
        # Insert notification cho từng user được giao
        import task_manager as tm
        for email in emails:
            if email != assigned_by_email:  # Không gửi cho chính người giao
                # Queue notification
                cursor.execute("""
                    INSERT INTO notification_queue (user_email, task_id, task_title, task_description, notification_type)
                    VALUES (?, ?, ?, ?, 'ASSIGNED')
                """, (email, task_id, task_title, task_description or '', ))
                print(f"📬 [Notification] Đã queue notification ASSIGNED cho {email} (task #{task_id})")
                
                # Create acknowledgment request
                tm.create_acknowledgment_request(task_id, email)
                print(f"✅ [Acknowledgment] Đã tạo yêu cầu xác nhận cho {email} (task #{task_id})")
        
        conn.commit()
        conn.close()
        
    except Exception as e:
        print(f"⚠️ [Notification] Lỗi khi gửi assignment notification: {e}")
        import traceback
        traceback.print_exc()

def parse_rrule_to_trigger(rrule_str, start_time):
    """
    Parse RRULE string thành APScheduler trigger
    Format: TYPE:REPEAT;FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,FR;COUNT=10
    
    Returns: (trigger, recur_type, count)
    """
    if not rrule_str:
        return None, None, None
    
    parts = rrule_str.split(';')
    rule_dict = {}
    
    for part in parts:
        if ':' in part:
            key, val = part.split(':', 1)
            rule_dict[key.upper()] = val.upper()
        elif '=' in part:
            key, val = part.split('=', 1)
            rule_dict[key.upper()] = val
    
    recur_type = rule_dict.get('TYPE', 'REPEAT')  # REPEAT or REMIND
    freq = rule_dict.get('FREQ', '').upper()
    interval = int(rule_dict.get('INTERVAL', 1))
    count = int(rule_dict.get('COUNT', 0)) if 'COUNT' in rule_dict else None  # Lấy COUNT
    
    # Tránh chạy ngay lập tức nếu start_time quá gần hiện tại
    from datetime import timedelta
    now = datetime.now(VN_TZ)
    if start_time < now + timedelta(seconds=30):
        print(f"⚠️ [Scheduler] start_time {start_time} đã qua hoặc quá gần, điều chỉnh thành now + interval")
        
        if freq == 'MINUTELY':
            start_time = now + timedelta(minutes=interval)
        elif freq == 'HOURLY':
            start_time = now + timedelta(hours=interval)
        elif freq == 'DAILY':
            start_time = now + timedelta(days=interval)
        elif freq == 'WEEKLY':
            start_time = now + timedelta(days=7*interval)
        elif freq == 'MONTHLY':
            start_time = now + timedelta(days=30*interval)
        elif freq == 'YEARLY':
            start_time = now + timedelta(days=365*interval)
        else:
            start_time = now + timedelta(minutes=1)  # Default: 1 phút sau
        
        print(f"   → New start_time: {start_time}")
    
    if freq == 'MINUTELY':
        trigger = IntervalTrigger(minutes=interval, start_date=start_time, timezone=VN_TZ, end_date=None)
    elif freq == 'HOURLY':
        trigger = IntervalTrigger(hours=interval, start_date=start_time, timezone=VN_TZ, end_date=None)
    elif freq == 'DAILY':
        trigger = IntervalTrigger(days=interval, start_date=start_time, timezone=VN_TZ, end_date=None)
    elif freq == 'WEEKLY':
        # Parse BYDAY (MO,TU,WE,TH,FR,SA,SU)
        byday_str = rule_dict.get('BYDAY', '')
        day_map = {'MO': 'mon', 'TU': 'tue', 'WE': 'wed', 'TH': 'thu', 'FR': 'fri', 'SA': 'sat', 'SU': 'sun'}
        days = [day_map[d.strip()] for d in byday_str.split(',') if d.strip() in day_map]
        
        if not days:
            days = None  # Every day
        
        # Extract hour and minute from start_time
        hour = start_time.hour
        minute = start_time.minute
        
        trigger = CronTrigger(
            day_of_week=','.join(days) if days else None,
            hour=hour,
            minute=minute,
            timezone=VN_TZ
        )
    elif freq == 'MONTHLY':
        trigger = IntervalTrigger(weeks=4*interval, start_date=start_time, timezone=VN_TZ, end_date=None)
    elif freq == 'YEARLY':
        trigger = IntervalTrigger(days=365*interval, start_date=start_time, timezone=VN_TZ, end_date=None)
    else:
        # Once (no recurrence)
        trigger = DateTrigger(run_date=start_time, timezone=VN_TZ)
        count = 1  # Chỉ 1 lần
    
    return trigger, recur_type, count

def task_reminder_job(task_id, recur_type, count_limit=None):
    """
    Job callback khi đến hạn task
    Args:
        task_id: ID của task
        recur_type: REPEAT hoặc REMIND
        count_limit: Số lần tối đa được phép chạy (từ COUNT trong RRULE)
    """
    print(f"⏰ [Scheduler] Task #{task_id} triggered (type: {recur_type}, count_limit: {count_limit})")
    
    try:
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import task_manager as tm
        
        # QUAN TRỌNG: Dùng PostgreSQL thay vì SQLite
        # Get task info from PostgreSQL
        task = tm.get_task_by_id(task_id)
        
        if not task:
            print(f"⚠️ [Scheduler] Task #{task_id} not found in PostgreSQL")
            return
        
        # SQLite cho tracking và notification queue (temporary storage)
        conn = sqlite3.connect(os.path.join(os.path.dirname(__file__), "user_data", "users.sqlite"))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Tạo bảng tracking nếu chưa có
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS task_run_count (
                task_id INTEGER PRIMARY KEY,
                run_count INTEGER DEFAULT 0,
                last_run_at DATETIME
            )
        """)
        
        # Lấy số lần đã chạy
        cursor.execute("SELECT run_count FROM task_run_count WHERE task_id = ?", (task_id,))
        count_row = cursor.fetchone()
        
        if count_row:
            current_run = count_row[0] + 1
        else:
            current_run = 1
        
        # Kiểm tra xem đã vượt quá giới hạn chưa
        if count_limit and current_run > count_limit:
            print(f"🛑 [Scheduler] Task #{task_id} đã chạy {count_row[0]}/{count_limit} lần. DỪNG job.")
            # Xóa job khỏi scheduler
            try:
                job_id = f"task-{task_id}"
                SCHEDULER.remove_job(job_id)
                print(f"✅ [Scheduler] Đã xóa job {job_id}")
            except:
                pass
            conn.close()
            return
        
        # Cập nhật số lần chạy
        if count_row:
            cursor.execute(
                "UPDATE task_run_count SET run_count = ?, last_run_at = CURRENT_TIMESTAMP WHERE task_id = ?",
                (current_run, task_id)
            )
        else:
            cursor.execute(
                "INSERT INTO task_run_count (task_id, run_count, last_run_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
                (task_id, current_run)
            )
        conn.commit()
        
        count_info = f" ({current_run}/{count_limit})" if count_limit else f" (lần {current_run})"
        print(f"📊 [Scheduler] Task #{task_id} chạy lần thứ {current_run}{count_info}")
        
        # Create notification queue table if not exists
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
        
        # Insert notification for task owner
        user_email = task['user_email']
        cursor.execute("""
            INSERT INTO notification_queue (user_email, task_id, task_title, task_description, notification_type)
            VALUES (?, ?, ?, ?, ?)
        """, (user_email, task_id, task['title'], task.get('description') or '', recur_type))
        
        # Insert notification for assigned users
        assigned_to = task.get('assigned_to')
        if assigned_to:
            for email in assigned_to.split(','):
                email = email.strip()
                if email and email != user_email:
                    cursor.execute("""
                        INSERT INTO notification_queue (user_email, task_id, task_title, task_description, notification_type)
                        VALUES (?, ?, ?, ?, ?)
                    """, (email, task_id, task['title'], task.get('description') or '', recur_type))
        
        conn.commit()
        conn.close()
        
        print(f"✅ [Scheduler] Notification queued for task #{task_id} (type: {recur_type})")
        
        if recur_type == 'REPEAT':
            print(f"🔁 [Scheduler] Creating new task from #{task_id}")
            # Clone task with new due_date based on recurrence
            if task.get('recurrence_rule'):
                # Parse next due date from RRULE
                # For now, just log
                print(f"   → Would create new task based on RRULE: {task['recurrence_rule']}")
        else:
            print(f"🔔 [Scheduler] Reminder only (no new task)")
            
    except Exception as e:
        print(f"❌ [Scheduler] Error in task_reminder_job: {e}")
        import traceback
        traceback.print_exc()

@app.route('/api/delete-file', methods=['POST'])
def delete_file():
    """API để xóa file từ CustomElement"""
    try:
        data = request.json
        doc_id = data.get('doc_id')
        file_path = data.get('file_path')
        
        if not doc_id or not file_path:
            return jsonify({"error": "Missing doc_id or file_path"}), 400
        
        # 1. Xóa metadata từ vectorstore
        try:
            conn = get_vectorstore_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM embeddings WHERE id = ?", (doc_id,))
            conn.commit()
            conn.close()
            print(f"✅ [API] Đã xóa metadata: {doc_id}")
        except Exception as e:
            print(f"⚠️ [API] Lỗi xóa metadata: {e}")
        
        # 2. Xóa file trên disk
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                print(f"✅ [API] Đã xóa file: {file_path}")
        except Exception as e:
            print(f"⚠️ [API] Lỗi xóa file: {e}")
        
        return jsonify({"success": True, "message": "Đã xóa thành công"})
        
    except Exception as e:
        print(f"❌ [API] Lỗi delete_file: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/edit-file', methods=['POST'])
def edit_file():
    """API để sửa tên/note của file"""
    try:
        data = request.json
        doc_id = data.get('doc_id')
        new_name = data.get('new_name')
        new_note = data.get('new_note')
        
        if not doc_id:
            return jsonify({"error": "Missing doc_id"}), 400
        
        # Cập nhật metadata trong vectorstore
        # (Logic này phức tạp hơn, cần update content trong ChromaDB)
        # Tạm thời return success
        
        return jsonify({"success": True, "message": "Đã cập nhật (chức năng đang phát triển)"})
        
    except Exception as e:
        print(f"❌ [API] Lỗi edit_file: {e}") 
        return jsonify({"error": str(e)}), 500

@app.route('/api/download-file', methods=['GET'])
def download_file():
    """API để tải file gốc (không bị zip) - SỬA LỖI: Xử lý khi file_path là thư mục"""
    try:
        file_path = request.args.get('file_path')
        filename_param = request.args.get('filename')  # optional: original filename from client 
        
        # DEBUG: In ra để kiểm tra
        print(f"\n[DEBUG Download] ========== START ==========")
        print(f"[DEBUG Download] Received file_path: '{file_path}'")
        print(f"[DEBUG Download] Received filename: '{filename_param}'")
        
        if not file_path:
            print(f"[DEBUG Download] ERROR: file_path is None or empty")
            return jsonify({"error": "file_path parameter is missing"}), 400
        
        # ===== SỬA LỖI: XỬ LÝ KHI file_path LÀ THƯ MỤC HOẶC FILE KHÔNG TỒN TẠI =====
        # Chuẩn hóa đường dẫn (chuyển / thành \ trên Windows)
        file_path = os.path.normpath(file_path)
        print(f"[DEBUG Download] Normalized file_path: '{file_path}'")
        
        if os.path.isdir(file_path):
            print(f"[DEBUG Download] WARNING: file_path is a DIRECTORY: '{file_path}'")
            print(f"[DEBUG Download] Trying to find file in public/files using filename: '{filename_param}'")
            
            # Nếu file_path là thư mục, tìm file trong thư mục public/files
            # bằng cách dùng filename_param
            if filename_param:
                # Thử tìm file trong PUBLIC_FILES_DIR
                potential_path = os.path.join(PUBLIC_FILES_DIR, filename_param)
                print(f"[DEBUG Download] Checking potential path: '{potential_path}'")
                
                if os.path.isfile(potential_path):
                    print(f"[DEBUG Download] Found file at: '{potential_path}'")
                    file_path = potential_path
                else:
                    # Thử tìm file có tên tương tự trong PUBLIC_FILES_DIR
                    print(f"[DEBUG Download] Searching for similar files in PUBLIC_FILES_DIR...")
                    found = False
                    for f in os.listdir(PUBLIC_FILES_DIR):
                        if filename_param.lower() in f.lower():
                            file_path = os.path.join(PUBLIC_FILES_DIR, f)
                            print(f"[DEBUG Download] Found similar file: '{file_path}'")
                            found = True
                            break
                    
                    if not found:
                        print(f"[DEBUG Download] ERROR: Could not find file in PUBLIC_FILES_DIR")
                        return jsonify({
                            "error": f"Path is a directory and could not find file: {filename_param}"
                        }), 400
            else:
                print(f"[DEBUG Download] ERROR: Path is a directory and no filename provided")
                return jsonify({"error": f"Path is a directory: {file_path}"}), 400
        
        # Kiểm tra xem file có tồn tại không, nếu không thì tìm trong PUBLIC_FILES_DIR
        if not os.path.exists(file_path):
            print(f"[DEBUG Download] WARNING: File does not exist at: '{file_path}'")
            if filename_param:
                # Lấy chỉ tên file từ file_path (bỏ đường dẫn)
                basename = os.path.basename(file_path)
                potential_path = os.path.join(PUBLIC_FILES_DIR, basename)
                print(f"[DEBUG Download] Trying with basename in PUBLIC_FILES_DIR: '{potential_path}'")
                
                if os.path.isfile(potential_path):
                    print(f"[DEBUG Download] Found file at: '{potential_path}'")
                    file_path = potential_path
                else:
                    print(f"[DEBUG Download] File still not found. Searching for similar files...")
                    found = False
                    for f in os.listdir(PUBLIC_FILES_DIR):
                        if basename.lower() in f.lower() or filename_param.lower() in f.lower():
                            file_path = os.path.join(PUBLIC_FILES_DIR, f)
                            print(f"[DEBUG Download] Found similar file: '{file_path}'")
                            found = True
                            break
                    
                    if not found:
                        print(f"[DEBUG Download] ERROR: Could not find file anywhere")
                        return jsonify({"error": f"File not found: {file_path}"}), 404
        # ===== KẾT THÚC SỬA LỖI =====
        
        print(f"[DEBUG Download] Final file_path: '{file_path}'")
        print(f"[DEBUG Download] File exists: {os.path.exists(file_path)}")
        print(f"[DEBUG Download] Is file: {os.path.isfile(file_path)}")
            
        if not os.path.exists(file_path):
            print(f"[DEBUG Download] ERROR: File not found at: {file_path}")
            return jsonify({"error": f"File not found: {file_path}"}), 404
            
        if not os.path.isfile(file_path):
            print(f"[DEBUG Download] ERROR: Path is not a file!")
            return jsonify({"error": f"Path is not a file: {file_path}"}), 400
        
        # Lấy tên file gốc (ưu tiên tên gốc truyền lên nếu có)
        filename = filename_param or os.path.basename(file_path)
        
        # ===== SỬA LỖI: THÊM EXTENSION VÀO FILENAME =====
        # Nếu filename không có extension, lấy từ file_path
        if filename and '.' not in filename:
            ext = os.path.splitext(file_path)[1]
            if ext:
                filename = filename + ext
                print(f"[DEBUG Download] Added extension: '{ext}' to filename")
        
        print(f"[DEBUG Download] Final filename: '{filename}'")
        
        # Detect mimetype
        import mimetypes
        mimetype, _ = mimetypes.guess_type(filename)
        if not mimetype:
            mimetype = 'application/octet-stream'
        
        print(f"[DEBUG Download] Mimetype: {mimetype}")
        print(f"[DEBUG Download] Sending file...")
        
        # Stream file trực tiếp về browser với mimetype đúng
        from flask import send_file
        result = send_file(
            file_path,
            as_attachment=True,
            download_name=filename,
            mimetype=mimetype
        )
        
        print(f"[DEBUG Download] ========== SUCCESS ==========\n")
        return result
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ [API] Lỗi download_file: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({"status": "ok"})

@app.route('/api/get-users', methods=['GET'])
def get_users():
    """API để lấy danh sách users cho dropdown assign"""
    try:
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import task_manager as tm
        
        users = tm.get_all_users()
        return jsonify({"success": True, "users": users})
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ [API] Lỗi get_users: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/get-filtered-tasks', methods=['GET'])
def get_filtered_tasks():
    """API để lấy filtered tasks từ session (cho xem_cong_viec_cua)"""
    try:
        # Get session_id from query param
        session_id = request.args.get('session_id')
        if not session_id:
            return jsonify({"error": "Missing session_id"}), 400
        
        # Try to get filtered_tasks from Chainlit session
        # Note: This is a simplified version - in production you'd need proper session management
        # For now, we'll return all tasks if session lookup fails
        
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import task_manager as tm
        
        # Fallback: get all tasks if no filter
        user_email = request.args.get('user_email')
        assigned_to = request.args.get('assigned_to')
        
        tasks = tm.get_tasks(
            user_email=user_email if user_email else None,
            assigned_to=assigned_to if assigned_to else None
        )
        
        return jsonify({"success": True, "tasks": tasks})
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ [API] Lỗi get_filtered_tasks: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/scheduler/jobs', methods=['GET'])
def get_scheduler_jobs():
    """API để xem danh sách jobs trong scheduler"""
    try:
        if not SCHEDULER:
            return jsonify({"error": "Scheduler not initialized"}), 500
        
        jobs = []
        for job in SCHEDULER.get_jobs():
            jobs.append({
                'id': job.id,
                'name': job.name,
                'next_run_time': str(job.next_run_time) if job.next_run_time else None,
                'trigger': str(job.trigger)
            })
        
        return jsonify({
            "success": True, 
            "scheduler_running": SCHEDULER.running,
            "jobs_count": len(jobs),
            "jobs": jobs
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ [API] Lỗi get_scheduler_jobs: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/edit-task', methods=['POST'])
def edit_task():
    """API để sửa task từ TaskGrid"""
    try:
        data = request.json
        print(f"\n[DEBUG] Received data: {data}\n")
        
        task_id = data.get('task_id')
        title = data.get('title')
        description = data.get('description')
        due_date = data.get('due_date')
        priority = data.get('priority')
        tags = data.get('tags')  # List
        recurrence_rule = data.get('recurrence_rule')  # RRULE string
        assigned_to = data.get('assigned_to')  # Comma-separated emails

        # Cho phép client gửi null để clear assigned_to
        if 'assigned_to' in data and assigned_to is None:
            assigned_to = ''
        
        if not task_id:
            return jsonify({"error": "Missing task_id"}), 400
        
        # Import task_manager
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import task_manager as tm
        
        print(f"[DEBUG] Updating task #{task_id}...")
        print(f"  - due_date: {due_date}")
        print(f"  - assigned_to: {assigned_to}")
        print(f"  - recurrence_rule: {recurrence_rule}")
        
        # Get user_email từ task hiện tại (frontend không gửi)
        existing_task = tm.get_task_by_id(task_id)
        if not existing_task:
            return jsonify({"error": "Task not found"}), 404
        
        user_email = existing_task.get('user_email', 'default@local')
        print(f"  - user_email (from DB): {user_email}")

        # Chuẩn hóa danh sách người được giao trước khi cập nhật
        old_assigned = set()
        if existing_task.get('assigned_to'):
            old_assigned = {e.strip() for e in existing_task['assigned_to'].split(',') if e and e.strip()}
        new_assigned_set = {e.strip() for e in assigned_to.split(',')} if assigned_to else set()
        new_assigned_set = {e for e in new_assigned_set if e}
        
        
        # Update task
        success = tm.update_task(
            task_id=task_id,
            user_email=user_email,
            title=title if title else None,
            description=description if description else None,
            due_date=due_date if due_date else None,
            priority=priority if priority else None,
            tags=tags if tags else None,
            assigned_to=assigned_to,
            recurrence_rule=recurrence_rule
        )
        
        print(f"[DEBUG] Update result: {success}")
        
        if success:
            print(f"✅ [API] Đã cập nhật task #{task_id} (recurrence: {recurrence_rule}, assigned_to: {assigned_to})")
            
            # Gửi notification cho users mới được giao task
            newly_assigned = new_assigned_set - old_assigned
            removed_assigned = old_assigned - new_assigned_set

            if newly_assigned:
                print(f"📬 [Notification] Phát hiện {len(newly_assigned)} user mới được giao: {newly_assigned}")
                send_assignment_notification(
                    task_id=task_id,
                    task_title=title or existing_task.get('title', ''),
                    task_description=description or existing_task.get('description', ''),
                    assigned_emails=list(newly_assigned),
                    assigned_by_email=user_email
                )

            if removed_assigned:
                print(f"🧹 [Acknowledgment] Loại bỏ {len(removed_assigned)} user khỏi danh sách xác nhận: {removed_assigned}")
                tm.remove_acknowledgment_requests(task_id, list(removed_assigned))
            
            # Update scheduler with RRULE logic
            if recurrence_rule and due_date:
                try:
                    init_scheduler()
                    
                    # Remove old job if exists
                    job_id = f"task-{task_id}"
                    try:
                        SCHEDULER.remove_job(job_id)
                        print(f"🗑️ [Scheduler] Removed old job: {job_id}")
                    except:
                        pass
                    
                    # Parse due_date
                    if isinstance(due_date, str):
                        # Try multiple formats including dd/mm/yyyy
                        for fmt in ['%d/%m/%Y %H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%dT%H:%M']:
                            try:
                                start_time = datetime.strptime(due_date, fmt)
                                break
                            except:
                                continue
                        else:
                            print(f"⚠️ [Scheduler] Invalid date format: {due_date}")
                            return jsonify({"success": True, "message": f"Đã cập nhật task #{task_id} (no scheduler)"})
                    else:
                        start_time = due_date
                    
                    start_time = VN_TZ.localize(start_time) if start_time.tzinfo is None else start_time
                    
                    # Parse RRULE and create trigger
                    trigger, recur_type, count_limit = parse_rrule_to_trigger(recurrence_rule, start_time)
                    
                    if trigger:
                        # Reset run count khi update job mới
                        conn = sqlite3.connect(os.path.join(os.path.dirname(__file__), "user_data", "users.sqlite"))
                        cursor = conn.cursor()
                        cursor.execute("""
                            CREATE TABLE IF NOT EXISTS task_run_count (
                                task_id INTEGER PRIMARY KEY,
                                run_count INTEGER DEFAULT 0,
                                last_run_at DATETIME
                            )
                        """)
                        cursor.execute("DELETE FROM task_run_count WHERE task_id = ?", (task_id,))
                        conn.commit()
                        conn.close()
                        
                        SCHEDULER.add_job(
                            task_reminder_job,
                            trigger=trigger,
                            id=job_id,
                            args=[task_id, recur_type, count_limit],  # Truyền count_limit
                            replace_existing=True
                        )
                        next_run = SCHEDULER.get_job(job_id).next_run_time if SCHEDULER.get_job(job_id) else None
                        count_info = f" (max {count_limit} lần)" if count_limit else ""
                        print(f"✅ [Scheduler] Added job: {job_id}{count_info}")
                        print(f"   → Trigger: {trigger}")
                        print(f"   → Type: {recur_type}")
                        print(f"   → Next run: {next_run}")
                    else:
                        print(f"⚠️ [Scheduler] No trigger created for RRULE: {recurrence_rule}")
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    print(f"⚠️ [Scheduler] Failed to update: {e}")
            
            return jsonify({"success": True, "message": f"Đã cập nhật task #{task_id}"})
        else:
            return jsonify({"error": "Task not found or no changes"}), 404
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ [API] Lỗi edit_task: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/delete-task', methods=['POST'])
def delete_task():
    """API để xóa task từ TaskGrid"""
    try:
        data = request.json
        task_id = data.get('task_id')
        
        if not task_id:
            return jsonify({"error": "Missing task_id"}), 400
        
        # Import task_manager
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import task_manager as tm
        
        # Get user_email from existing task (because frontend doesn't send it)
        existing_task = tm.get_task_by_id(task_id)
        if not existing_task:
            return jsonify({"error": "Task not found"}), 404
        
        user_email = existing_task.get('user_email', 'default@local')
        print(f"[DEBUG] Deleting task #{task_id} for user {user_email}")
        
        # 1. Xóa scheduler job nếu có
        try:
            init_scheduler()
            job_id = f"task-{task_id}"
            SCHEDULER.remove_job(job_id)
            print(f"🗑️ [Scheduler] Removed job: {job_id}")
        except Exception as e:
            print(f"⚠️ [Scheduler] Job {job_id} không tồn tại hoặc đã xóa: {e}")
        
        # 2. Xóa notification chưa gửi trong queue
        try:
            conn = sqlite3.connect(os.path.join(os.path.dirname(__file__), "user_data", "users.sqlite"))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM notification_queue WHERE task_id = ? AND sent = 0", (task_id,))
            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()
            if deleted_count > 0:
                print(f"🗑️ [Notification] Xóa {deleted_count} notification chưa gửi cho task #{task_id}")
        except Exception as e:
            print(f"⚠️ [Notification] Lỗi xóa notification queue: {e}")
        
        # 3. Xóa run count tracking
        try:
            conn = sqlite3.connect(os.path.join(os.path.dirname(__file__), "user_data", "users.sqlite"))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM task_run_count WHERE task_id = ?", (task_id,))
            conn.commit()
            conn.close()
            print(f"🗑️ [Tracking] Xóa run count cho task #{task_id}")
        except Exception as e:
            print(f"⚠️ [Tracking] Lỗi xóa run count: {e}")
        
        # 4. Xóa task khỏi database
        success = tm.delete_task(task_id, user_email)
        
        if success:
            print(f"✅ [API] Đã xóa task #{task_id} và toàn bộ dữ liệu liên quan")
            return jsonify({"success": True, "message": f"Đã xóa task #{task_id}"})
        else:
            return jsonify({"error": "Task not found"}), 404
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ [API] Lỗi delete_task: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/complete-task', methods=['POST'])
def complete_task():
    """API để đánh dấu hoàn thành task từ TaskGrid"""
    try:
        data = request.json
        task_id = data.get('task_id')
        
        if not task_id:
            return jsonify({"error": "Missing task_id"}), 400
        
        # Import task_manager
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import task_manager as tm
        
        # Get user_email from session
        user_email = data.get('user_email', 'default@local')
        
        success = tm.mark_complete(task_id, user_email)
        
        if success:
            print(f"✅ [API] Đã hoàn thành task #{task_id}")
            return jsonify({"success": True, "message": f"Đã hoàn thành task #{task_id}"})
        else:
            return jsonify({"error": "Task not found"}), 404
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ [API] Lỗi complete_task: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/acknowledge-task', methods=['POST'])
def acknowledge_task():
    """API để xác nhận nhận task từ TaskGrid"""
    try:
        data = request.json
        task_id = data.get('task_id')
        user_email = data.get('user_email', 'default@local')
        
        if not task_id:
            return jsonify({"error": "Missing task_id"}), 400
        
        # Import task_manager
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import task_manager as tm
        
        success = tm.acknowledge_task(task_id, user_email)
        
        if success:
            print(f"✅ [API] User {user_email} đã xác nhận task #{task_id}")
            return jsonify({"success": True, "message": f"Đã xác nhận task #{task_id}"})
        else:
            return jsonify({"error": "Failed to acknowledge task"}), 500
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ [API] Lỗi acknowledge_task: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/task-acknowledgments/<int:task_id>', methods=['GET'])
def get_task_acknowledgments(task_id):
    """API để lấy trạng thái xác nhận của task"""
    try:
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import task_manager as tm
        
        ack_status = tm.get_acknowledgment_status(task_id)
        
        return jsonify({
            "success": True,
            "task_id": task_id,
            "acknowledgments": ack_status
        })
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ [API] Lỗi get_task_acknowledgments: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/register-fcm-token', methods=['POST'])
def register_fcm_token():
    """API để đăng ký FCM token từ frontend"""
    try:
        data = request.json
        fcm_token = data.get('token')
        user_email = data.get('user_email', 'default@local')
        
        if not fcm_token:
            return jsonify({"error": "Missing FCM token"}), 400
        
        # Connect to users.db
        conn = sqlite3.connect(os.path.join(os.path.dirname(__file__), "user_data", "users.sqlite"))
        cursor = conn.cursor()
        
        # Insert or replace FCM token
        cursor.execute("""
            INSERT OR REPLACE INTO fcm_tokens (user_email, fcm_token, created_at, updated_at)
            VALUES (?, ?, datetime('now'), datetime('now'))
        """, (user_email, fcm_token))
        
        conn.commit()
        conn.close()
        
        return jsonify({"success": True, "message": "Token registered"})
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

# Global storage for user selections
USER_SELECTIONS = {}

@app.route('/api/store-selection', methods=['POST', 'OPTIONS'])
def store_selection():
    """API lưu selection từ UserGrid vào memory và trả về task data nếu là filter"""
    # Handle preflight
    if request.method == 'OPTIONS':
        return jsonify({"success": True}), 200
    
    try:
        print(f"[Store Selection] Received request: {request.json}")
        data = request.json
        selected_emails = data.get('selected_emails', [])
        context = data.get('context', 'task')
        action_type = data.get('action_type', 'select')
        
        if not selected_emails:
            return jsonify({"error": "No users selected"}), 400
        
        # Generate unique ID
        import uuid, time
        selection_id = str(uuid.uuid4())[:8]
        
        # Store in global dict with timestamp
        USER_SELECTIONS[selection_id] = {
            'selected_emails': selected_emails,
            'context': context,
            'timestamp': time.time(),
            'action_type': action_type
        }
        
        print(f"[Store Selection] ID={selection_id}, Emails={selected_emails}, Context={context}")
        
        response_data = {
            "success": True,
            "selection_id": selection_id,
            "count": len(selected_emails)
        }
        
        # If filter mode, fetch tasks immediately
        if action_type == 'filter':
            # Get current user from request (need to pass from frontend)
            current_user = data.get('current_user_email')
            if current_user:
                import sys
                import os
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                import task_manager as tm
                
                # Get tasks for selected users
                all_tasks = []
                for email in selected_emails:
                    tasks = tm.get_tasks(
                        user_email=None,
                        assigned_to=email,
                        status=None
                    )
                    # Filter: only tasks created by current user
                    filtered = [t for t in tasks if t.get('assigned_by') == current_user]
                    all_tasks.extend(filtered)
                
                response_data['tasks'] = all_tasks
                response_data['task_count'] = len(all_tasks)
        
        return jsonify(response_data)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/api/get-pending-selection', methods=['GET'])
def get_pending_selection():
    """Get pending user selection for a specific user email."""
    try:
        current_user = request.args.get('user_email')
        if not current_user:
            return jsonify({"success": False, "error": "Missing user_email"}), 400
        
        # Find matching selection for this user
        for sel_id, sel_data in USER_SELECTIONS.items():
            if sel_data.get('context') == 'filter':
                # Check if created recently (within last 2 minutes)
                import time
                if time.time() - sel_data.get('timestamp', 0) < 120:
                    return jsonify({
                        "success": True,
                        "selection_id": sel_id,
                        "selected_emails": sel_data.get('selected_emails', []),
                        "context": sel_data.get('context')
                    })
        
        return jsonify({"success": False, "message": "No pending selection"})
        
    except Exception as e:
        logging.error(f"[Get Pending Selection] Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/api/clear-selection', methods=['POST'])
def clear_selection():
    """Clear a pending user selection."""
    try:
        data = request.json or {}
        user_email = data.get('user_email')
        
        if not user_email:
            return jsonify({"success": False, "error": "Missing user_email"}), 400
        
        # Remove all filter selections (they're temporary)
        cleared = 0
        to_remove = []
        for sel_id, sel_data in USER_SELECTIONS.items():
            if sel_data.get('context') == 'filter':
                to_remove.append(sel_id)
        
        for sel_id in to_remove:
            del USER_SELECTIONS[sel_id]
            cleared += 1
        
        return jsonify({"success": True, "cleared_count": cleared})
        
    except Exception as e:
        logging.error(f"[Clear Selection] Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

# Global storage for programmatic messages
PENDING_MESSAGES = {}

@app.route('/api/send-message', methods=['POST', 'OPTIONS'])
def send_message():
    """Store message to be processed by Chainlit on_message handler"""
    if request.method == 'OPTIONS':
        return '', 204
    
    try:
        data = request.json
        user_email = data.get('user_email')
        message_text = data.get('message_text')
        
        if not user_email or not message_text:
            return jsonify({"error": "Missing user_email or message_text"}), 400
        
        # Store message to be picked up by on_message
        PENDING_MESSAGES[user_email] = {
            'text': message_text,
            'timestamp': datetime.now().isoformat()
        }
        
        logging.info(f"[API] Stored pending message for {user_email}: {message_text}")
        return jsonify({"success": True, "message": "Message stored for processing"})
        
    except Exception as e:
        logging.error(f"[Send Message] Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/api/get-pending-message', methods=['POST', 'OPTIONS'])
def get_pending_message():
    """Retrieve and clear pending message for user"""
    if request.method == 'OPTIONS':
        return '', 204
    
    try:
        data = request.json
        user_email = data.get('user_email')
        
        if not user_email:
            return jsonify({"error": "Missing user_email"}), 400
        
        # Get and remove pending message
        pending = PENDING_MESSAGES.pop(user_email, None)
        
        if pending:
            logging.info(f"[API] Retrieved pending message for {user_email}: {pending['text']}")
            return jsonify({"success": True, "message": pending})
        else:
            return jsonify({"success": True, "message": None})
        
    except Exception as e:
        logging.error(f"[Get Pending Message] Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/api/filter-user-tasks', methods=['POST', 'OPTIONS'])
def filter_user_tasks():
    """Handle user selection for filtering tasks - returns task data immediately (supports multi-select)"""
    if request.method == 'OPTIONS':
        return '', 204
    
    try:
        import task_manager as tm
        
        data = request.json
        selected_emails = data.get('selected_emails')  # Now accepts array of emails
        current_user_email = data.get('current_user_email')
        
        if not selected_emails or not current_user_email:
            return jsonify({"error": "Missing required fields"}), 400
        
        # Support both single email (string) and multiple emails (array)
        if isinstance(selected_emails, str):
            selected_emails = [selected_emails]
        
        logging.info(f"[Filter Tasks] User={current_user_email}, Targets={selected_emails}")
        
        # Get tasks for all selected users
        all_filtered_tasks = []
        for email in selected_emails:
            tasks = tm.get_tasks(
                user_email=None,
                assigned_to=email,
                status=None
            )
            # Filter: only tasks created by current user
            filtered = [t for t in tasks if t.get('assigned_by') == current_user_email]
            all_filtered_tasks.extend(filtered)
        
        filtered_tasks = all_filtered_tasks
        
        if not filtered_tasks:
            return jsonify({
                "success": True,
                "tasks": [],
                "message": f"Bạn chưa giao công việc nào cho {selected_email}"
            })
        
        # Get user names
        all_users = tm.get_all_users()
        user_name_map = {u['email']: u.get('name') or u['email'].split('@')[0] for u in all_users}
        
        # Build task data
        task_data = []
        for task in filtered_tasks:
            import json
            tags_list = task.get('tags', [])
            if isinstance(tags_list, str):
                try:
                    tags_list = json.loads(tags_list)
                except:
                    tags_list = []
            
            due_date = task.get('due_date')
            if due_date and hasattr(due_date, 'strftime'):
                due_date = due_date.strftime('%d/%m/%Y %H:%M')
            elif due_date:
                due_date = str(due_date)
            
            task_data.append({
                "id": task['id'],
                "title": task['title'],
                "description": task.get('description', ''),
                "due_date": due_date,
                "priority": task.get('priority', 'medium'),
                "tags": tags_list,
                "is_completed": task.get('is_completed', False),
                "recurrence_rule": task.get('recurrence_rule', ''),
                "assigned_to": task.get('assigned_to', ''),
                "assigned_to_name": user_name_map.get(task.get('assigned_to', ''), ''),
                "assigned_by": task.get('assigned_by', ''),
                "assigned_by_name": user_name_map.get(task.get('assigned_by', ''), ''),
                "user_email": current_user_email,
                "acknowledgments": []
            })
        
        target_name = user_name_map.get(selected_email, selected_email.split('@')[0])
        
        return jsonify({
            "success": True,
            "tasks": task_data,
            "target_name": target_name,
            "task_count": len(task_data)
        })
        
    except Exception as e:
        logging.error(f"[Filter Tasks] Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/api/user-selection-assign', methods=['POST'])
def user_selection_assign():
    """API xử lý chọn user để giao việc"""
    try:
        data = request.json
        selected_emails = data.get('selected_emails', [])
        context = data.get('context', 'task')
        
        if not selected_emails:
            return jsonify({"error": "No users selected"}), 400
        
        # Store in global variable or session (simplified for now)
        # In production, use proper session management
        print(f"[User Selection Assign] Selected: {selected_emails}, Context: {context}")
        
        # TODO: Trigger task creation with selected users
        # For now, just return success
        return jsonify({
            "success": True,
            "message": f"Đã chọn {len(selected_emails)} user",
            "selected_emails": selected_emails
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/api/user-selection-filter', methods=['POST'])
def user_selection_filter():
    """API xử lý chọn user để xem công việc (filter)"""
    try:
        data = request.json
        selected_emails = data.get('selected_emails', [])
        context = data.get('context', 'filter')
        
        if not selected_emails:
            return jsonify({"error": "No users selected"}), 400
        
        print(f"[User Selection Filter] Selected: {selected_emails}, Context: {context}")
        
        # Get tasks for selected users
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import task_manager as tm
        
        # Get current user from session (simplified - in production use proper auth)
        # For now, we'll need to pass user_email from frontend
        user_email = data.get('current_user_email')
        
        if not user_email:
            return jsonify({"error": "Missing current_user_email"}), 400
        
        # Get tasks for all selected users
        all_tasks = []
        for email in selected_emails:
            tasks = tm.get_tasks(
                user_email=None,
                assigned_to=email,
                status=None
            )
            # Filter: only tasks created by current user
            filtered = [t for t in tasks if t.get('assigned_by') == user_email]
            all_tasks.extend(filtered)
        
        return jsonify({
            "success": True,
            "tasks": all_tasks,
            "selected_count": len(selected_emails)
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("🚀 API Server đang chạy trên http://localhost:8001")
    print("   - DELETE FILE: POST /api/delete-file")
    print("   - EDIT FILE:   POST /api/edit-file")
    print("   - EDIT TASK:   POST /api/edit-task")
    print("   - DELETE TASK: POST /api/delete-task")
    print("   - COMPLETE TASK: POST /api/complete-task")
    print("   - GET USERS:   GET  /api/get-users")
    print("   - REGISTER FCM TOKEN: POST /api/register-fcm-token")
    print()
    
    # Initialize scheduler
    init_scheduler()
    print(f"✅ [API] Server khởi động trên port {API_SERVER_PORT}")
    print()
    
    app.run(host='0.0.0.0', port=API_SERVER_PORT, debug=False)
