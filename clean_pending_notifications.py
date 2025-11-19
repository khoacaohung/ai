#!/usr/bin/env python3
"""Script để xóa tất cả notification chưa gửi và scheduler jobs"""

import sqlite3
import os
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

# Connect to SQLite database
db_path = os.path.join("user_data", "users.sqlite")
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

print("\n" + "="*60)
print("CLEAN PENDING NOTIFICATIONS & SCHEDULER JOBS")
print("="*60)

# 1. Kiểm tra các bảng có sẵn
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [row[0] for row in cursor.fetchall()]
print(f"\n📋 Các bảng trong database: {', '.join(tables)}")

# 2. Xóa notification chưa gửi
if 'notification_queue' in tables:
    cursor.execute("SELECT COUNT(*) FROM notification_queue WHERE sent = 0")
    pending_count = cursor.fetchone()[0]
    print(f"\n🔔 Notification chưa gửi: {pending_count}")
    
    if pending_count > 0:
        cursor.execute("DELETE FROM notification_queue WHERE sent = 0")
        print(f"✅ Đã xóa {cursor.rowcount} notification")
    else:
        print("✅ Không có notification nào cần xóa")
else:
    print("\n⚠️ Bảng notification_queue không tồn tại")

# 3. Xóa run count tracking
if 'task_run_count' in tables:
    cursor.execute("SELECT COUNT(*) FROM task_run_count")
    count = cursor.fetchone()[0]
    print(f"\n📊 Run count tracking: {count}")
    
    if count > 0:
        cursor.execute("DELETE FROM task_run_count")
        print(f"✅ Đã xóa {cursor.rowcount} run count")
else:
    print("\n⚠️ Bảng task_run_count không tồn tại (sẽ được tạo khi job chạy)")

conn.commit()
conn.close()

# 4. Xóa tất cả APScheduler jobs
try:
    jobstores = {
        'default': SQLAlchemyJobStore(url='sqlite:///user_data/users.sqlite')
    }
    scheduler = BackgroundScheduler(jobstores=jobstores)
    scheduler.start()
    
    jobs = scheduler.get_jobs()
    print(f"\n⏰ APScheduler jobs đang chạy: {len(jobs)}")
    
    if jobs:
        for job in jobs:
            print(f"   - {job.id}: {job.next_run_time}")
        
        # Xóa tất cả jobs
        for job in jobs:
            scheduler.remove_job(job.id)
        
        print(f"✅ Đã xóa {len(jobs)} scheduler jobs")
    else:
        print("✅ Không có scheduler job nào đang chạy")
    
    scheduler.shutdown()
except Exception as e:
    print(f"\n⚠️ Lỗi khi xóa scheduler jobs: {e}")

print("\n" + "="*60)
print("✅ HOÀN TẤT - Đã xóa tất cả notification và jobs đang chờ")
print("="*60 + "\n")
