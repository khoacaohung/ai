"""
Reminder Tools Module
Handles reminder/notification scheduling operations
"""

import asyncio
import uuid
from datetime import datetime
from typing import Dict, Any, List, Tuple

import reminder_manager as rm
from core_logic.helpers import parse_when_to_dt, _fmt_dt, timestamp as _timestamp


async def execute_tao_loi_nhac(
    context: Any,
    noi_dung_nhac: str,
    thoi_gian: str,
    escalate: bool = False
) -> Dict[str, Any]:
    """
    Create a reminder/scheduled notification.
    
    Args:
        context: UserContext with vectorstore, llm, user info, scheduler
        noi_dung_nhac: Reminder content/message
        thoi_gian: When to remind (datetime string or natural language)
        escalate: Enable escalation if not acknowledged
    
    Returns:
        dict: {
            "type": "text",
            "content": "Success message",
            "success": True,
            "reminder_id": "job_id",
            "scheduled_time": "formatted datetime"
        }
    """
    try:
        # Validate inputs
        noti_text = (noi_dung_nhac or "").strip()
        if not noti_text:
            return {
                "type": "text",
                "content": "❌ Lỗi: Cần nội dung nhắc nhở",
                "success": False
            }
        
        # Get dependencies from context
        vectorstore = context.vectorstore
        llm = context.llm
        user_id = context.user_email
        scheduler = context.scheduler
        
        if not scheduler:
            return {
                "type": "text",
                "content": "❌ Lỗi: Scheduler không khả dụng",
                "success": False
            }
        
        # Parse time
        dt_when = await parse_when_to_dt(thoi_gian, llm)
        
        # Import trigger types
        from apscheduler.triggers.date import DateTrigger
        from apscheduler.triggers.interval import IntervalTrigger
        from apscheduler.triggers.cron import CronTrigger
        from pytz import timezone
        
        VN_TZ = timezone('Asia/Ho_Chi_Minh')
        
        # Check for interval reminder (repeat every X seconds)
        repeat_sec = _parse_repeat_to_seconds(thoi_gian)
        if repeat_sec > 0:
            trigger = IntervalTrigger(seconds=repeat_sec, timezone=VN_TZ)
            job_id = f"reminder-interval-{user_id}-{uuid.uuid4().hex[:6]}"
            
            # Add job to scheduler
            scheduler.add_job(
                _do_push_notification,
                trigger=trigger,
                id=job_id,
                args=[user_id, noti_text],
                replace_existing=False,
                misfire_grace_time=60
            )
            
            # Save to vectorstore for persistence
            await _save_reminder_to_vectorstore(
                vectorstore=vectorstore,
                llm=llm,
                user_id=user_id,
                noti_text=noti_text,
                job_id=job_id,
                reminder_type="INTERVAL",
                schedule_info=f"every={repeat_sec}s"
            )
            
            return {
                "type": "text",
                "content": f"🔁 ĐÃ LÊN LỊCH LẶP: '{noti_text}' • mỗi {repeat_sec} giây",
                "success": True,
                "reminder_id": job_id,
                "repeat_interval": repeat_sec
            }
        
        # Check for cron schedule (weekly, monthly, daily)
        cron = _detect_cron_schedule(thoi_gian)
        if cron:
            job_id = f"reminder-cron-{user_id}-{uuid.uuid4().hex[:6]}"
            
            scheduler.add_job(
                _do_push_notification,
                trigger=cron["trigger"],
                id=job_id,
                args=[user_id, noti_text],
                replace_existing=False,
                misfire_grace_time=60
            )
            
            await _save_reminder_to_vectorstore(
                vectorstore=vectorstore,
                llm=llm,
                user_id=user_id,
                noti_text=noti_text,
                job_id=job_id,
                reminder_type="CRON",
                schedule_info=f"type={cron['type']} | {thoi_gian}"
            )
            
            return {
                "type": "text",
                "content": f"📅 ĐÃ LÊN LỊCH ({cron['type']}): '{noti_text}' • {thoi_gian}",
                "success": True,
                "reminder_id": job_id,
                "cron_type": cron['type']
            }
        
        # One-time reminder
        trigger = DateTrigger(run_date=dt_when, timezone=VN_TZ)
        
        if escalate:
            # Escalation reminder (repeats every 5s if not acknowledged)
            job_id = f"first-{user_id}-{uuid.uuid4().hex[:6]}"
            
            scheduler.add_job(
                _first_fire_escalation_job,
                trigger=trigger,
                id=job_id,
                args=[user_id, noti_text, 5],
                replace_existing=False,
                misfire_grace_time=60
            )
            
            await _save_reminder_to_vectorstore(
                vectorstore=vectorstore,
                llm=llm,
                user_id=user_id,
                noti_text=noti_text,
                job_id=job_id,
                reminder_type="ESCALATE",
                schedule_info=f"when={_fmt_dt(dt_when)}"
            )
            
            return {
                "type": "text",
                "content": f"⏰ ĐÃ LÊN LỊCH (Leo thang): '{noti_text}' • lúc {_fmt_dt(dt_when)}",
                "success": True,
                "reminder_id": job_id,
                "scheduled_time": _fmt_dt(dt_when),
                "escalate": True
            }
        else:
            # Simple one-time reminder
            job_id = f"reminder-{user_id}-{uuid.uuid4().hex[:6]}"
            
            scheduler.add_job(
                _do_push_notification,
                trigger=trigger,
                id=job_id,
                args=[user_id, noti_text],
                replace_existing=False,
                misfire_grace_time=60
            )
            
            await _save_reminder_to_vectorstore(
                vectorstore=vectorstore,
                llm=llm,
                user_id=user_id,
                noti_text=noti_text,
                job_id=job_id,
                reminder_type="ONCE",
                schedule_info=f"when={_fmt_dt(dt_when)}"
            )
            
            return {
                "type": "text",
                "content": f"⏰ ĐÃ LÊN LỊCH (1 lần): '{noti_text}' • lúc {_fmt_dt(dt_when)}",
                "success": True,
                "reminder_id": job_id,
                "scheduled_time": _fmt_dt(dt_when)
            }
            
    except Exception as e:
        print(f"❌ [execute_tao_loi_nhac] Error: {e}")
        import traceback
        traceback.print_exc()
        return {
            "type": "text",
            "content": f"❌ Lỗi khi tạo nhắc nhở: {e}",
            "success": False
        }


async def execute_xem_loi_nhac(
    context: Any
) -> Dict[str, Any]:
    """
    List all active reminders for current user.
    
    Args:
        context: UserContext with scheduler, user info
    
    Returns:
        dict: {
            "type": "reminder_list",
            "content": "Text summary",
            "success": True,
            "reminders": [...],
            "total": count
        }
    """
    try:
        scheduler = context.scheduler
        user_id = context.user_email
        
        if not scheduler:
            return {
                "type": "text",
                "content": "❌ Lỗi: Scheduler không khả dụng",
                "success": False
            }
        
        # Get all active reminders
        all_reminders = rm.list_active_reminders(
            scheduler=scheduler,
            active_escalations={},  # TODO: Get from context if available
            job_kind_func=_job_kind,
            fmt_dt_func=_fmt_dt
        )
        
        # Filter by user_id
        user_reminders = [
            r for r in all_reminders 
            if r.get("session_id") == user_id or r.get("id", "").find(user_id) >= 0
        ]
        
        if not user_reminders:
            return {
                "type": "text",
                "content": "📭 Bạn chưa có nhắc nhở nào đang chờ",
                "success": True,
                "reminders": [],
                "total": 0
            }
        
        # Format output
        lines = [f"⏰ **Danh sách {len(user_reminders)} nhắc nhở:**\n"]
        for idx, rem in enumerate(user_reminders, 1):
            kind = rem.get("kind", "unknown")
            text = rem.get("text", "")
            next_run = rem.get("next_run", "")
            job_id = rem.get("id", "")
            
            lines.append(f"{idx}. **{text}**")
            lines.append(f"   • Loại: {kind}")
            if next_run:
                lines.append(f"   • Lần chạy tiếp: {next_run}")
            lines.append(f"   • ID: `{job_id}`\n")
        
        content = "\n".join(lines)
        
        return {
            "type": "reminder_list",
            "content": content,
            "success": True,
            "reminders": user_reminders,
            "total": len(user_reminders)
        }
        
    except Exception as e:
        print(f"❌ [execute_xem_loi_nhac] Error: {e}")
        import traceback
        traceback.print_exc()
        return {
            "type": "text",
            "content": f"❌ Lỗi khi xem nhắc nhở: {e}",
            "success": False
        }


async def execute_xoa_loi_nhac(
    context: Any,
    noi_dung_nhac_nho: str
) -> Dict[str, Any]:
    """
    Find and delete reminders matching query text.
    
    Args:
        context: UserContext with scheduler, user info
        noi_dung_nhac_nho: Query text to find reminders
    
    Returns:
        dict: {
            "type": "text",
            "content": "Success message",
            "success": True,
            "deleted_count": count,
            "deleted_ids": [...]
        }
    """
    try:
        scheduler = context.scheduler
        user_id = context.user_email
        
        if not scheduler:
            return {
                "type": "text",
                "content": "❌ Lỗi: Scheduler không khả dụng",
                "success": False
            }
        
        # Find reminders matching text
        found_reminders = rm.find_reminders_by_text(scheduler, noi_dung_nhac_nho)
        
        if not found_reminders:
            return {
                "type": "text",
                "content": f"ℹ️ Không tìm thấy nhắc nhở nào khớp với '{noi_dung_nhac_nho}'",
                "success": True,
                "deleted_count": 0,
                "deleted_ids": []
            }
        
        # Filter by user_id (only delete user's own reminders)
        user_reminders = [
            r for r in found_reminders
            if r.get("id", "").find(user_id) >= 0
        ]
        
        if not user_reminders:
            return {
                "type": "text",
                "content": f"ℹ️ Tìm thấy {len(found_reminders)} nhắc nhở, nhưng không phải của bạn",
                "success": True,
                "deleted_count": 0,
                "deleted_ids": []
            }
        
        # Delete reminders
        deleted_ids = []
        for reminder in user_reminders:
            job_id = reminder.get("id")
            try:
                scheduler.remove_job(job_id)
                deleted_ids.append(job_id)
            except Exception as e:
                print(f"⚠️ Không thể xóa job {job_id}: {e}")
        
        if deleted_ids:
            content = f"✅ Đã xóa {len(deleted_ids)} nhắc nhở khớp với '{noi_dung_nhac_nho}'"
            if len(user_reminders) > len(deleted_ids):
                content += f"\n⚠️ (Có {len(user_reminders) - len(deleted_ids)} nhắc nhở không thể xóa)"
            
            return {
                "type": "text",
                "content": content,
                "success": True,
                "deleted_count": len(deleted_ids),
                "deleted_ids": deleted_ids
            }
        else:
            return {
                "type": "text",
                "content": f"❌ Không thể xóa nhắc nhở nào",
                "success": False,
                "deleted_count": 0,
                "deleted_ids": []
            }
            
    except Exception as e:
        print(f"❌ [execute_xoa_loi_nhac] Error: {e}")
        import traceback
        traceback.print_exc()
        return {
            "type": "text",
            "content": f"❌ Lỗi khi xóa nhắc nhở: {e}",
            "success": False
        }


# =========================================================
# HELPER FUNCTIONS (Private)
# =========================================================

def _parse_repeat_to_seconds(text: str) -> int:
    """
    Parse repeat interval from text (e.g., "mỗi 30 giây", "every 5 minutes")
    Returns 0 if not a repeat interval.
    """
    import re
    text = text.lower()
    
    # Try to match patterns like "mỗi X giây/phút/giờ"
    patterns = [
        (r'(\d+)\s*gi[aâ]y', 1),          # X giây
        (r'(\d+)\s*ph[uú]t', 60),         # X phút
        (r'(\d+)\s*gi[ờo]', 3600),        # X giờ
        (r'every\s+(\d+)\s*sec', 1),      # every X sec
        (r'every\s+(\d+)\s*min', 60),     # every X min
        (r'every\s+(\d+)\s*hour', 3600),  # every X hour
    ]
    
    for pattern, multiplier in patterns:
        match = re.search(pattern, text)
        if match:
            num = int(match.group(1))
            return num * multiplier
    
    return 0


def _detect_cron_schedule(text: str) -> Dict[str, Any]:
    """
    Detect cron schedule from text.
    Returns dict with trigger and type, or None if not a cron schedule.
    """
    from apscheduler.triggers.cron import CronTrigger
    from pytz import timezone
    import re
    
    VN_TZ = timezone('Asia/Ho_Chi_Minh')
    text = text.lower()
    
    # Daily at specific time
    daily_match = re.search(r'h[àa]ng\s*ng[àa]y.*?(\d{1,2})[hH:]\s*(\d{0,2})', text)
    if daily_match:
        hour = int(daily_match.group(1))
        minute = int(daily_match.group(2)) if daily_match.group(2) else 0
        return {
            "trigger": CronTrigger(hour=hour, minute=minute, timezone=VN_TZ),
            "type": "daily"
        }
    
    # Weekly on specific day
    VN_DOW = {
        "thứ 2": "mon", "thu 2": "mon", "thứ hai": "mon",
        "thứ 3": "tue", "thu 3": "tue", "thứ ba": "tue",
        "thứ 4": "wed", "thu 4": "wed", "thứ tư": "wed",
        "thứ 5": "thu", "thu 5": "thu", "thứ năm": "thu",
        "thứ 6": "fri", "thu 6": "fri", "thứ sáu": "fri",
        "thứ 7": "sat", "thu 7": "sat", "thứ bảy": "sat",
        "chủ nhật": "sun", "chu nhat": "sun", "cn": "sun",
    }
    
    for vn_day, en_day in VN_DOW.items():
        if vn_day in text:
            time_match = re.search(r'(\d{1,2})[hH:]\s*(\d{0,2})', text)
            hour = int(time_match.group(1)) if time_match else 8
            minute = int(time_match.group(2)) if time_match and time_match.group(2) else 0
            return {
                "trigger": CronTrigger(day_of_week=en_day, hour=hour, minute=minute, timezone=VN_TZ),
                "type": f"weekly ({vn_day})"
            }
    
    return None


async def _save_reminder_to_vectorstore(
    vectorstore: Any,
    llm: Any,
    user_id: str,
    noti_text: str,
    job_id: str,
    reminder_type: str,
    schedule_info: str
) -> None:
    """
    Save reminder metadata to vectorstore for persistence.
    """
    try:
        # Extract facts from reminder text (optional - can be improved)
        facts_list = []  # TODO: Call LLM to extract facts if needed
        
        # Current timestamp
        current_timestamp = _timestamp()
        
        # Metadata
        metadata = {
            "user_id": user_id,
            "entry_type": "reminder",
            "file_type": "text",
            "timestamp": current_timestamp,
            "job_id": job_id,
            "reminder_type": reminder_type
        }
        
        # Text to save
        texts_to_save = [
            f"[REMINDER_{reminder_type}] {schedule_info} | {noti_text} | job_id={job_id}"
        ] + facts_list
        
        metadatas = [metadata.copy() for _ in texts_to_save]
        
        await asyncio.to_thread(
            vectorstore.add_texts,
            texts=texts_to_save,
            metadatas=metadatas
        )
        
    except Exception as e:
        print(f"⚠️ Warning: Could not save reminder to vectorstore: {e}")


def _do_push_notification(user_id: str, message: str) -> None:
    """
    Push notification to user (placeholder - needs actual implementation).
    """
    print(f"🔔 [NOTIFICATION] User: {user_id} | Message: {message}")
    # TODO: Implement actual push notification logic


def _first_fire_escalation_job(user_id: str, message: str, interval_sec: int) -> None:
    """
    First fire for escalation job (placeholder).
    """
    print(f"🔔 [ESCALATION] User: {user_id} | Message: {message} | Interval: {interval_sec}s")
    # TODO: Implement escalation logic


def _job_kind(job_id: str, trigger: Any) -> str:
    """
    Determine job kind from job_id and trigger.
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
