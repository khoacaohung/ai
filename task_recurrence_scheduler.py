"""
Task Recurrence Scheduler
Tự động tạo tasks mới theo recurrence_rule (RRULE format)

Chạy hàng ngày lúc 00:00 để:
1. Query tất cả tasks có recurrence_rule
2. Parse RRULE để tính next occurrence
3. Tạo task instance mới nếu đến ngày
"""

import sys
import os
import re
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import pytz

# Setup path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from task_module import task_manager as tm
from postgres_utils import execute_query, get_connection

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")

# Day mapping for BYDAY
DAY_MAP = {
    'MO': 0, 'TU': 1, 'WE': 2, 'TH': 3, 'FR': 4, 'SA': 5, 'SU': 6
}
DAY_NAME = {
    0: 'Thứ 2', 1: 'Thứ 3', 2: 'Thứ 4', 3: 'Thứ 5', 
    4: 'Thứ 6', 5: 'Thứ 7', 6: 'Chủ nhật'
}


def parse_rrule(rule_string: str) -> Dict:
    """
    Parse RRULE format string
    
    Example: "TYPE:REPEAT;FREQ=WEEKLY;INTERVAL=1;BYDAY=MO,WE,FR"
    
    Returns:
        {
            'type': 'repeat' | 'remind',
            'freq': 'daily' | 'weekly' | 'monthly' | 'yearly',
            'interval': 1,
            'byday': [0, 2, 4],  # Monday, Wednesday, Friday
            'bymonthday': [1, 15],
            'count': 10,
            'until': datetime
        }
    """
    if not rule_string or rule_string.lower() == 'once':
        return None
    
    result = {
        'type': 'repeat',
        'freq': None,
        'interval': 1,
        'byday': [],
        'bymonthday': [],
        'count': None,
        'until': None
    }
    
    rule_upper = rule_string.upper()
    parts = rule_upper.split(';')
    
    for part in parts:
        part = part.strip()
        
        if part.startswith('TYPE:'):
            result['type'] = part.split(':')[1].lower()
        elif part.startswith('FREQ='):
            result['freq'] = part.split('=')[1].lower()
        elif part.startswith('INTERVAL='):
            try:
                result['interval'] = int(part.split('=')[1])
            except:
                result['interval'] = 1
        elif part.startswith('BYDAY='):
            days_str = part.split('=')[1]
            days = []
            for day in days_str.split(','):
                day = day.strip()
                if day in DAY_MAP:
                    days.append(DAY_MAP[day])
            result['byday'] = sorted(days)
        elif part.startswith('BYMONTHDAY='):
            days_str = part.split('=')[1]
            result['bymonthday'] = [int(d.strip()) for d in days_str.split(',') if d.strip().isdigit()]
        elif part.startswith('COUNT='):
            try:
                result['count'] = int(part.split('=')[1])
            except:
                pass
        elif part.startswith('UNTIL='):
            try:
                until_str = part.split('=')[1]
                # Format: YYYYMMDD or YYYY-MM-DD
                if '-' in until_str:
                    result['until'] = datetime.strptime(until_str, '%Y-%m-%d')
                else:
                    result['until'] = datetime.strptime(until_str, '%Y%m%d')
            except:
                pass
    
    return result if result['freq'] else None


def get_next_occurrence(rule: Dict, last_due_date: datetime, today: datetime) -> Optional[datetime]:
    """
    Tính ngày occurrence tiếp theo dựa trên rule
    
    Args:
        rule: Parsed RRULE dict
        last_due_date: Due date của task gốc
        today: Ngày hiện tại
    
    Returns:
        Next occurrence datetime hoặc None nếu hết occurrences
    """
    if not rule:
        return None
    
    freq = rule.get('freq')
    interval = rule.get('interval', 1)
    byday = rule.get('byday', [])
    bymonthday = rule.get('bymonthday', [])
    until = rule.get('until')
    count = rule.get('count')
    
    # Check UNTIL limit
    if until and today > until:
        return None
    
    # Giữ nguyên giờ từ last_due_date
    hour = last_due_date.hour if last_due_date else 9
    minute = last_due_date.minute if last_due_date else 0
    
    next_date = None
    
    if freq == 'daily':
        # Hàng ngày
        next_date = datetime.combine(today, datetime.min.time().replace(hour=hour, minute=minute))
        
    elif freq == 'weekly':
        # Hàng tuần theo BYDAY
        if byday:
            today_weekday = today.weekday()
            for day in byday:
                if day == today_weekday:
                    next_date = datetime.combine(today, datetime.min.time().replace(hour=hour, minute=minute))
                    break
        else:
            # Không có BYDAY, lặp theo weekday của last_due_date
            if last_due_date and today.weekday() == last_due_date.weekday():
                next_date = datetime.combine(today, datetime.min.time().replace(hour=hour, minute=minute))
                
    elif freq == 'monthly':
        # Hàng tháng
        if bymonthday:
            if today.day in bymonthday:
                next_date = datetime.combine(today, datetime.min.time().replace(hour=hour, minute=minute))
        else:
            # Lặp theo ngày trong tháng của last_due_date
            if last_due_date and today.day == last_due_date.day:
                next_date = datetime.combine(today, datetime.min.time().replace(hour=hour, minute=minute))
                
    elif freq == 'yearly':
        # Hàng năm
        if last_due_date and today.month == last_due_date.month and today.day == last_due_date.day:
            next_date = datetime.combine(today, datetime.min.time().replace(hour=hour, minute=minute))
    
    return next_date


def check_existing_occurrence(original_task_id: int, occurrence_date: datetime) -> bool:
    """
    Kiểm tra đã tạo occurrence cho ngày này chưa
    Tránh duplicate tasks
    
    Returns:
        True nếu đã tồn tại
    """
    date_str = occurrence_date.strftime('%d/%m/%Y')
    
    query = """
        SELECT COUNT(*) as count FROM tasks 
        WHERE recurrence_parent_id = %s 
        AND due_date LIKE %s
    """
    
    result = execute_query(query, params=(original_task_id, f'{date_str}%'), fetch=True)
    return result[0]['count'] > 0 if result else False


def create_recurring_task_instance(original_task: Dict, occurrence_date: datetime) -> Optional[int]:
    """
    Tạo task instance mới từ template
    
    Args:
        original_task: Task gốc có recurrence_rule
        occurrence_date: Ngày occurrence mới
    
    Returns:
        New task ID hoặc None nếu lỗi
    """
    try:
        # Format due_date với giờ từ task gốc
        original_due = original_task.get('due_date', '')
        hour_min = '09:00'  # Default
        
        if original_due:
            # Parse giờ từ due_date gốc (format: dd/mm/yyyy HH:MM)
            match = re.search(r'(\d{2}:\d{2})', str(original_due))
            if match:
                hour_min = match.group(1)
        
        new_due_date_str = f"{occurrence_date.strftime('%d/%m/%Y')} {hour_min}"
        
        # Query insert
        query = """
            INSERT INTO tasks (
                user_email, title, description, due_date, 
                priority, tags, assigned_to, assigned_by, 
                recurrence_rule, recurrence_parent_id, status
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            ) RETURNING id
        """
        
        # Xác định status dựa trên assigned_to
        assigned_to = original_task.get('assigned_to')
        initial_status = 'pending_acceptance' if assigned_to else 'pending'
        
        params = (
            original_task.get('user_email'),
            original_task.get('title'),
            original_task.get('description'),
            new_due_date_str,
            original_task.get('priority', 'medium'),
            original_task.get('tags'),  # Already JSON string
            assigned_to,
            original_task.get('assigned_by'),
            original_task.get('recurrence_rule'),  # Keep rule for reference
            original_task.get('id'),  # Parent ID
            initial_status
        )
        
        result = execute_query(query, params=params, fetch=True)
        
        if result:
            new_task_id = result[0]['id']
            logger.info(f"✅ [Recurrence] Tạo task #{new_task_id} từ parent #{original_task.get('id')} cho ngày {new_due_date_str}")
            
            # Tạo acknowledgment requests nếu có assigned_to
            if assigned_to:
                assigned_list = [email.strip() for email in assigned_to.split(',') if email.strip()]
                for email in assigned_list:
                    tm.create_acknowledgment_request(new_task_id, email)
            
            return new_task_id
        
        return None
        
    except Exception as e:
        logger.error(f"❌ [Recurrence] Lỗi tạo task: {e}")
        return None


def add_recurrence_parent_id_column():
    """
    Thêm column recurrence_parent_id nếu chưa có
    """
    try:
        query = """
            ALTER TABLE tasks 
            ADD COLUMN IF NOT EXISTS recurrence_parent_id INTEGER REFERENCES tasks(id)
        """
        execute_query(query, fetch=False)
        logger.info("✅ [Recurrence] Column recurrence_parent_id đã sẵn sàng")
    except Exception as e:
        logger.warning(f"⚠️ [Recurrence] Không thể thêm column: {e}")


def process_recurring_tasks(dry_run: bool = False):
    """
    Main function - Xử lý tất cả recurring tasks
    
    Args:
        dry_run: True để chỉ log mà không tạo tasks thật
    """
    now = datetime.now(VN_TZ)
    today = now.date()
    
    logger.info(f"🔄 [Recurrence] Bắt đầu check tại {now.strftime('%d/%m/%Y %H:%M')}")
    
    # Ensure column exists
    add_recurrence_parent_id_column()
    
    # Get tasks with recurrence
    tasks = tm.get_tasks_with_recurrence()
    logger.info(f"📋 [Recurrence] Tìm thấy {len(tasks)} tasks có recurrence_rule")
    
    created_count = 0
    skipped_count = 0
    
    for task in tasks:
        task_id = task.get('id')
        title = task.get('title', 'Untitled')
        rule_str = task.get('recurrence_rule', '')
        due_date_str = task.get('due_date', '')
        
        # Skip nếu task đã completed
        if task.get('status') == 'completed':
            continue
        
        # Skip nếu là child task (recurrence_parent_id not null)
        if task.get('recurrence_parent_id'):
            continue
        
        # Parse rule
        rule = parse_rrule(rule_str)
        if not rule:
            continue
        
        # Parse due_date
        last_due_date = None
        if due_date_str:
            try:
                if '/' in due_date_str:
                    last_due_date = datetime.strptime(due_date_str.split()[0], '%d/%m/%Y')
                else:
                    last_due_date = datetime.strptime(due_date_str.split()[0], '%Y-%m-%d')
            except:
                pass
        
        # Get next occurrence
        next_occ = get_next_occurrence(rule, last_due_date, datetime.combine(today, datetime.min.time()))
        
        if next_occ:
            # Check đã tạo chưa
            if check_existing_occurrence(task_id, next_occ):
                logger.debug(f"⏭️ [Recurrence] Task #{task_id} đã có occurrence cho {today}")
                skipped_count += 1
                continue
            
            if dry_run:
                logger.info(f"🏃 [DRY-RUN] Sẽ tạo task từ #{task_id}: {title} cho ngày {today}")
            else:
                new_id = create_recurring_task_instance(task, next_occ)
                if new_id:
                    created_count += 1
    
    logger.info(f"✅ [Recurrence] Hoàn tất: {created_count} tasks được tạo, {skipped_count} bỏ qua")
    return created_count


def run_scheduler():
    """
    Run scheduler với APScheduler
    Chạy hàng ngày lúc 00:05
    """
    from apscheduler.schedulers.blocking import BlockingScheduler
    from apscheduler.triggers.cron import CronTrigger
    
    scheduler = BlockingScheduler(timezone=VN_TZ)
    
    # Chạy lúc 00:05 mỗi ngày
    scheduler.add_job(
        process_recurring_tasks,
        trigger=CronTrigger(hour=0, minute=5),
        id='task_recurrence_daily',
        name='Daily Task Recurrence Check',
        replace_existing=True
    )
    
    logger.info("🚀 [Recurrence Scheduler] Đã khởi động, chạy lúc 00:05 hàng ngày")
    
    try:
        scheduler.start()
    except KeyboardInterrupt:
        logger.info("👋 [Recurrence Scheduler] Đang dừng...")


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Task Recurrence Scheduler')
    parser.add_argument('--run-now', action='store_true', help='Chạy ngay thay vì schedule')
    parser.add_argument('--dry-run', action='store_true', help='Chỉ log, không tạo tasks')
    parser.add_argument('--daemon', action='store_true', help='Chạy như daemon với scheduler')
    
    args = parser.parse_args()
    
    if args.run_now:
        process_recurring_tasks(dry_run=args.dry_run)
    elif args.daemon:
        run_scheduler()
    else:
        # Default: chạy ngay 1 lần
        process_recurring_tasks(dry_run=args.dry_run)
