"""
Reminder Manager Module
Quản lý reminders/scheduled jobs, escalations tracking
"""
import re
from typing import List, Dict, Tuple, Union, Any, Optional
import unidecode


# =========================================================
# ESCALATION TRACKING STATE
# =========================================================
# Theo dõi các "escalating reminders" đang chạy theo từng session
ACTIVE_ESCALATIONS: Dict[str, Dict[str, Any]] = {}  # { user_id: { "repeat_job_id": str, "acked": bool } }


# =========================================================
# ESCALATION MANAGEMENT API
# =========================================================

def get_escalation_status(user_id: str) -> Optional[Dict[str, Any]]:
    """
    Lấy trạng thái escalation của user.
    
    Args:
        user_id: User ID hoặc session ID
        
    Returns:
        Dict chứa {"repeat_job_id": str, "acked": bool} hoặc None nếu không có
    """
    return ACTIVE_ESCALATIONS.get(user_id)


def is_escalation_acked(user_id: str) -> bool:
    """
    Kiểm tra xem escalation đã được acknowledge chưa.
    
    Args:
        user_id: User ID hoặc session ID
        
    Returns:
        True nếu đã ack hoặc không có escalation, False nếu đang active
    """
    status = ACTIVE_ESCALATIONS.get(user_id)
    if not status:
        return True  # Không có escalation = coi như đã ack
    return status.get("acked", False)


def set_escalation_acked(user_id: str, acked: bool = True):
    """
    Đánh dấu escalation là đã acknowledge.
    
    Args:
        user_id: User ID hoặc session ID
        acked: True để mark as acked, False để reset
    """
    if user_id in ACTIVE_ESCALATIONS:
        ACTIVE_ESCALATIONS[user_id]["acked"] = acked
        print(f"{'✅' if acked else '🔄'} [Escalation] {user_id} acked={acked}")


def register_escalation(user_id: str, repeat_job_id: str):
    """
    Đăng ký một escalation mới.
    
    Args:
        user_id: User ID hoặc session ID
        repeat_job_id: ID của repeat job trong scheduler
    """
    ACTIVE_ESCALATIONS[user_id] = {
        "repeat_job_id": repeat_job_id,
        "acked": False
    }
    print(f"📌 [Escalation] Registered {user_id} → job {repeat_job_id}")


def remove_escalation(user_id: str) -> Optional[Dict[str, Any]]:
    """
    Xóa escalation tracking của user.
    
    Args:
        user_id: User ID hoặc session ID
        
    Returns:
        Dict của escalation đã xóa, hoặc None nếu không có
    """
    removed = ACTIVE_ESCALATIONS.pop(user_id, None)
    if removed:
        print(f"🗑️ [Escalation] Removed {user_id}")
    return removed


def get_all_escalations() -> Dict[str, Dict[str, Any]]:
    """
    Lấy toàn bộ dict ACTIVE_ESCALATIONS (để tương thích với code cũ).
    
    Returns:
        Dict chứa tất cả escalations
    """
    return ACTIVE_ESCALATIONS


def find_reminders_by_text(scheduler: Any, text_query: str) -> List[dict]:
    """
    Tìm (không xóa) các job trong Scheduler khớp với text.
    
    Args:
        scheduler: APScheduler instance
        text_query: Text để tìm kiếm
    
    Returns:
        List of {"id": job_id, "text": job_text}
    """
    if not scheduler:
        return []
        
    found = []
    try:
        jobs = scheduler.get_jobs()
        for job in jobs:
            try:
                job_text = job.args[1]
                
                # Accent-insensitive search
                safe_query = unidecode.unidecode(text_query).lower()
                safe_job_text = unidecode.unidecode(job_text).lower()
                
                if safe_query in safe_job_text:
                    found.append({"id": job.id, "text": job_text})
            except (IndexError, TypeError):
                continue
    except Exception as e:
        print(f"❌ [reminder_manager] Lỗi find_reminders_by_text: {e}")

    return found


def delete_reminder_by_text(scheduler: Any, text_query: str, remove_reminder_func: callable) -> int:
    """
    Tìm và xóa các job trong Scheduler khớp với nội dung.
    
    Args:
        scheduler: APScheduler instance
        text_query: Text để tìm kiếm
        remove_reminder_func: Function để xóa reminder (job_id, session_id) -> (bool, str)
    
    Returns:
        Số lượng reminders đã xóa
    """
    if not scheduler:
        return 0
        
    deleted_count = 0
    try:
        jobs = scheduler.get_jobs()
        # Duyệt qua list cố định vì ta sẽ thay đổi list gốc
        for job in list(jobs):
            try:
                job_text = job.args[1]
                # So sánh (không phân biệt chữ hoa/thường, khớp một phần)
                if text_query.lower() in job_text.lower():
                    # Gọi hàm remove_reminder
                    ok, msg = remove_reminder_func(job.id, job.args[0])
                    if ok:
                        deleted_count += 1
            except (IndexError, TypeError):
                # Job này không phải job nhắc nhở
                continue
                
    except Exception as e:
        print(f"❌ [reminder_manager] Lỗi delete_reminder_by_text: {e}")
        return 0
        
    print(f"[reminder_manager] Đã xóa {deleted_count} nhắc nhở khớp với: '{text_query}'")
    return deleted_count


def list_active_reminders(scheduler: Any, active_escalations: Dict, job_kind_func: callable, fmt_dt_func: callable) -> List[dict]:
    """
    Lấy danh sách tất cả reminders đang active.
    
    Args:
        scheduler: APScheduler instance
        active_escalations: Dict tracking escalation status
        job_kind_func: Function để xác định loại job (job_id, trigger) -> str
        fmt_dt_func: Function để format datetime -> str
    
    Returns:
        List of reminder dicts
    """
    out = []
    try:
        if not scheduler:
            return []
        jobs = scheduler.get_jobs()
    except Exception as e:
        print(f"[reminder_manager] get_jobs error: {e}")
        jobs = []
        
    for job in jobs:
        jid = job.id or ""
        
        # Bỏ qua các job hệ thống
        if jid.startswith("sync_users_job") or \
           jid.startswith("taskpush-") or \
           jid.startswith("temp-"):
            continue
            
        trig = job.trigger
        kind = job_kind_func(jid, trig)
        sess = None
        text = ""
        try:
            args = job.args or []
            if len(args) >= 2:
                sess = args[0]
                text = args[1]
        except Exception:
            pass

        esc_active = False
        if sess and sess in active_escalations:
            esc_active = not active_escalations[sess].get("acked", False)

        out.append({
            "id": jid,
            "kind": kind,
            "next_run": fmt_dt_func(job.next_run_time) if job.next_run_time else None,
            "text": text,
            "session_id": sess,
            "escalation_active": esc_active,
        })
    return sorted(out, key=lambda x: (x["text"], x["kind"], x["next_run"] or ""))


def remove_reminder(scheduler: Any, job_id: str, session_id: Union[str, None], cancel_escalation_func: callable) -> Tuple[bool, str]:
    """
    Hủy 1 job theo id. Nếu có session_id: tắt luôn leo thang.
    
    Args:
        scheduler: APScheduler instance
        job_id: ID của job cần xóa
        session_id: Session ID (optional)
        cancel_escalation_func: Function để cancel escalation
    
    Returns:
        (success: bool, message: str)
    """
    try:
        if scheduler:
            scheduler.remove_job(job_id)
        msg = f"🗑️ Đã xóa lịch: {job_id}"
        if session_id:
            try:
                cancel_escalation_func(session_id)
                msg += " • (đã tắt leo thang nếu đang bật)"
            except Exception as e:
                msg += f" • (tắt leo thang lỗi: {e})"
        return True, msg
    except Exception as e:
        return False, f"❌ Không xóa được {job_id}: {e}"


def get_job_kind(job_id: str, trigger: Any) -> str:
    """
    Xác định loại job dựa vào ID và trigger.
    
    Args:
        job_id: Job ID
        trigger: APScheduler trigger
    
    Returns:
        Job kind description
    """
    if job_id.startswith("reminder-cron-"):
        return "cron (tuần/tháng/ngày)"
    if job_id.startswith("first-"):
        return "một lần (leo thang)"
    if job_id.startswith("repeat-"):
        return "lặp (leo thang 5s)"
    if job_id.startswith("reminder-"):
        t = trigger.__class__.__name__.lower()
        if "interval" in t: 
            return "lặp theo khoảng"
        if "date" in t:
            return "một lần"
    return trigger.__class__.__name__


def format_datetime(dt: Any) -> str:
    """
    Format datetime object to string.
    
    Args:
        dt: datetime object
    
    Returns:
        Formatted string
    """
    if not dt:
        return ""
    try:
        return dt.strftime("%d/%m/%Y %H:%M")
    except Exception:
        return str(dt)


# =========================================================
# HELPER FUNCTIONS (được sử dụng trong app.py)
# =========================================================

VN_DOW = {
    "thứ 2": "mon", "thu 2": "mon", "thứ hai": "mon", "thu hai": "mon", "t2": "mon",
    "thứ 3": "tue", "thu 3": "tue", "thứ ba": "tue",  "thu ba": "tue",  "t3": "tue",
    "thứ 4": "wed", "thu 4": "wed", "thứ tư": "wed",  "thu tu": "wed",  "t4": "wed",
    "thứ 5": "thu", "thu 5": "thu", "thứ năm": "thu", "thu nam": "thu", "t5": "thu",
    "thứ 6": "fri", "thu 6": "fri", "thứ sáu": "fri", "thu sau": "fri", "t6": "fri",
    "thứ 7": "sat", "thu 7": "sat", "thứ bảy": "sat", "thu bay": "sat", "t7": "sat",
    "chủ nhật": "sun", "chu nhat": "sun", "cn": "sun",
}


def parse_hour_minute(txt: str) -> Tuple[int, int]:
    """
    Rút hour:minute từ chuỗi (8h, 08:30, 8h30, 20h05...). Mặc định 08:00.
    
    Args:
        txt: String chứa thời gian
    
    Returns:
        (hour, minute)
    """
    txt = txt.strip()
    m = re.search(r"(\d{1,2})[:hH](\d{2})", txt)
    if m:
        hh = int(m.group(1))
        mm = int(m.group(2))
        return max(0, min(23, hh)), max(0, min(59, mm))
    m = re.search(r"(\d{1,2})[hH]?", txt)
    if m:
        hh = int(m.group(1))
        return max(0, min(23, hh)), 0
    return 8, 0


def sanitize_filename(text: str) -> str:
    """
    Biến một chuỗi bất kỳ thành tên file an toàn.
    
    Args:
        text: Text cần sanitize
    
    Returns:
        Safe filename
    """
    if not text:
        return "empty"
    text = text[:60]
    text = re.sub(r'[\\/*?:"<>|]', "", text)
    text = re.sub(r"[\s\n\t]+", "_", text).strip('_')
    try:
        text = unidecode.unidecode(text)
    except Exception:
        pass
    return text or "sanitized"
