"""
Task UI Manager Module
Di chuyển từ app.py để quản lý UI cho tasks (Chainlit)
"""
import os
import sys
import asyncio
import json
from datetime import datetime
from typing import List, Optional, Dict, Any

import chainlit as cl
from chainlit.element import CustomElement
from dateutil import parser as dtparser

# Thêm parent directory vào path để import các module khác
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Import task_manager từ cùng package
from task_module import task_manager as tm


# =========================================================
# HELPER FUNCTIONS (sẽ được inject từ app.py)
# =========================================================
_fmt_dt = None  # Format datetime function


def set_helper_functions(fmt_dt_fn):
    """
    Inject helper functions từ app.py
    """
    global _fmt_dt
    _fmt_dt = fmt_dt_fn


def _default_fmt_dt(dt: datetime) -> str:
    """Default datetime formatter nếu không inject được từ app.py"""
    return dt.strftime('%d/%m/%Y %H:%M')


# =========================================================
# UI DISPLAY FUNCTIONS
# =========================================================

async def ui_show_tasks_grid(
    user_email: str,
    filter_status: str = "uncompleted",
    title: str = None
):
    """
    Hiển thị tasks dưới dạng TaskGrid (CustomElement).
    
    Args:
        user_email: Email của user
        filter_status: "uncompleted", "completed", "all", hoặc status cụ thể
        title: Tiêu đề hiển thị (optional)
    """
    if not user_email:
        await cl.Message(content="❌ Lỗi: Không tìm thấy user_email.").send()
        return
    
    try:
        # Lấy tasks theo filter
        if filter_status == "uncompleted":
            all_tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=user_email,
                status=None
            )
            tasks = [t for t in all_tasks if t.get("status") != "completed"]
        elif filter_status == "completed":
            tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=user_email,
                status="completed"
            )
        elif filter_status == "all":
            tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=user_email,
                status=None
            )
        else:
            tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=user_email,
                status=filter_status
            )
        
        # Lấy stats
        stats = await asyncio.to_thread(tm.get_task_stats, user_email)
        
        if not tasks:
            await cl.Message(content=f"📭 Không có công việc nào ({filter_status})").send()
            return
        
        # Prepare tasks data
        tasks_data = []
        for task in tasks:
            due_date = task.get('due_date')
            if due_date and isinstance(due_date, datetime):
                due_date_str = due_date.strftime('%d/%m/%Y %H:%M')
            else:
                due_date_str = str(due_date) if due_date else ''
            
            # Get acknowledgments
            task_id = task['id']
            acknowledgments = []
            try:
                acks = await asyncio.to_thread(tm.get_acknowledgment_status, task_id)
                acknowledgments = acks if acks else []
            except Exception as e:
                print(f"[Task UI] Error fetching acks for task {task_id}: {e}")
            
            tasks_data.append({
                "id": task['id'],
                "title": task['title'],
                "description": task.get('description', ''),
                "due_date": due_date_str,
                "priority": task.get('priority', 'medium'),
                "tags": task.get('tags', []),
                "status": task.get('status', 'pending'),
                "is_completed": task.get('status') == 'completed',
                "recurrence_rule": task.get('recurrence_rule', ''),
                "assigned_to": task.get('assigned_to', ''),
                "assigned_by": task.get('assigned_by', ''),
                "user_email": user_email,
                "acknowledgments": acknowledgments
            })
        
        # Display title
        display_title = title or f"📋 Danh sách công việc ({filter_status})"
        
        # Send CustomElement
        # For production (nginx), use relative path "/api"
        # For development, use full URL with port
        api_base_url = os.getenv("API_BASE_URL", "")  # Empty string = relative path for nginx
        
        element = CustomElement(
            name="TaskGrid",
            props={
                "title": display_title,
                "tasks": tasks_data,
                "stats": stats,
                "currentUserEmail": user_email,
                "apiBaseUrl": api_base_url  # Pass API base URL
            },
            display="inline"
        )
        
        await cl.Message(
            content=f"📋 **Tìm thấy {len(tasks)} công việc ({filter_status})**",
            elements=[element]
        ).send()
        
        return len(tasks)
        
    except Exception as e:
        await cl.Message(content=f"❌ Lỗi khi hiển thị tasks: {e}").send()
        return 0


async def ui_show_pending_acceptance_tasks(user_email: str):
    """
    Hiển thị các tasks đang chờ user xác nhận.
    Dùng khi user login để check có task mới không.
    """
    if not user_email:
        return 0
    
    try:
        # Lấy tasks đang chờ xác nhận
        pending_tasks = await asyncio.to_thread(
            tm.get_tasks_pending_acceptance_for_user,
            user_email
        )
        
        pending_count = len(pending_tasks)
        print(f"📋 [Task UI] User {user_email} có {pending_count} task(s) đang chờ xác nhận")
        
        if pending_count == 0:
            return 0
        
        # Helper để lấy tên người gửi
        def get_sender_name(task):
            assigned_by = task.get('assigned_by', '')
            if assigned_by:
                all_users = tm.get_all_users()
                user = next((u for u in all_users if u['email'] == assigned_by), None)
                return user['name'] if user else assigned_by.split('@')[0]
            return 'Ai đó'
        
        if pending_count > 3:
            # NHIỀU TASKS → Hiển thị TaskGrid
            print(f"📋 [Task UI] {pending_count} tasks > 3 → Hiển thị TaskGrid")
            
            all_tasks_with_status = await asyncio.to_thread(
                tm.get_tasks_with_acknowledgment_status,
                user_email
            )
            
            stats = {
                "total": len(all_tasks_with_status),
                "pending": len([t for t in all_tasks_with_status if t.get('status') == 'pending']),
                "pending_acceptance": pending_count,
                "completed": len([t for t in all_tasks_with_status if t.get('status') == 'completed']),
                "high_priority": len([t for t in all_tasks_with_status if t.get('priority') == 'high'])
            }
            
            tasks_data = []
            for task in all_tasks_with_status:
                tasks_data.append({
                    "id": task.get('id'),
                    "title": task.get('title', ''),
                    "description": task.get('description', ''),
                    "due_date": task.get('due_date', ''),
                    "priority": task.get('priority', 'medium'),
                    "tags": task.get('tags', []),
                    "status": task.get('status', 'pending'),
                    "is_completed": task.get('is_completed', 0),
                    "assigned_to": task.get('assigned_to', ''),
                    "assigned_by": task.get('assigned_by', ''),
                    "recurrence_rule": task.get('recurrence_rule', ''),
                    "user_email": user_email,
                    "acknowledgments": task.get('acknowledgments', []),
                    "pending_action": task.get('pending_action', None)
                })
            
            await cl.Message(
                content=f"⚠️ **Bạn có {pending_count} công việc đang chờ xác nhận!**\n\n"
                        f"Vui lòng kiểm tra và xác nhận các công việc được giao bên dưới:",
            ).send()
            
            element = CustomElement(
                name="TaskGrid",
                props={
                    "title": f"📋 Công việc đang chờ xác nhận ({pending_count})",
                    "tasks": tasks_data,
                    "stats": stats,
                    "currentUserEmail": user_email,
                    "apiBaseUrl": ""  # Empty string = relative path for nginx proxy
                },
                display="inline"
            )
            
            await cl.Message(
                content="",
                elements=[element]
            ).send()
            
        else:
            # ÍT TASKS (1-3) → Hiện notification popup với action buttons
            print(f"📋 [Task UI] {pending_count} tasks (1-3) → Hiện notification")
            
            task_list = []
            actions = []
            
            for task in pending_tasks[:3]:
                task_id = task.get('id')
                title = task.get('title', 'Không có tiêu đề')
                sender = get_sender_name(task)
                due_date = task.get('due_date', 'Không có hạn')
                
                task_list.append(f"• **#{task_id}: {title}**\n  👤 Từ: {sender} | ⏰ Hạn: {due_date}")
                
                actions.append(
                    cl.Action(
                        name="ack_task",
                        payload={"task_id": task_id},
                        label=f"✅ Xác nhận #{task_id}",
                        description=f"Xác nhận nhận task: {title}"
                    )
                )
            
            actions.append(
                cl.Action(
                    name="view_tasks",
                    payload={},
                    label="📋 Xem tất cả công việc",
                    description="Mở danh sách công việc"
                )
            )
            
            message_content = (
                f"🔔 **Bạn có {pending_count} công việc mới được giao!**\n\n"
                + "\n\n".join(task_list) +
                f"\n\n💡 _Hãy xác nhận để bắt đầu công việc._"
            )
            
            await cl.Message(
                content=message_content,
                actions=actions
            ).send()
        
        return pending_count
        
    except Exception as e:
        print(f"❌ [Task UI] Lỗi hiển thị pending tasks: {e}")
        import traceback
        traceback.print_exc()
        return 0


async def ui_show_task_stats(user_email: str):
    """Hiển thị thống kê tasks của user."""
    if not user_email:
        await cl.Message(content="❌ Lỗi: Không tìm thấy user_email.").send()
        return
    
    try:
        stats = await asyncio.to_thread(tm.get_task_stats, user_email)
        
        result = f"""📊 **THỐNG KÊ CÔNG VIỆC**

📋 **Tổng số:** {stats.get('total', 0)}
⏳ **Đang chờ:** {stats.get('pending', 0)}
✅ **Hoàn thành:** {stats.get('completed', 0)}
⚠️ **Quá hạn:** {stats.get('overdue', 0)}

**Theo mức độ ưu tiên:**
🔴 High: {stats.get('by_priority', {}).get('high', 0)}
🟡 Medium: {stats.get('by_priority', {}).get('medium', 0)}
🟢 Low: {stats.get('by_priority', {}).get('low', 0)}
"""
        await cl.Message(content=result).send()
        
    except Exception as e:
        await cl.Message(content=f"❌ Lỗi khi lấy thống kê: {e}").send()


# =========================================================
# LEGACY UI FUNCTIONS (giữ lại để tương thích)
# =========================================================

async def ui_show_uncompleted_tasks_legacy(
    user_id_str: str,
    get_tasks_fn,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    filter_title: str = ""
):
    """
    Legacy function hiển thị tasks từ SQLite (để tương thích ngược).
    Sẽ bị deprecated sau khi migrate hoàn toàn sang PostgreSQL.
    """
    if not user_id_str:
        await cl.Message(content="❌ Lỗi: Không tìm thấy user_id_str.").send()
        return

    tasks = await asyncio.to_thread(
        get_tasks_fn,
        user_id_str,
        status="uncompleted",
        start_date=start_date,
        end_date=end_date
    )
    
    if filter_title:
        title = f"📝 **{len(tasks)} công việc chưa hoàn thành (cho '{filter_title}'):**"
    else:
        title = f"📝 **Danh sách {len(tasks)} công việc (Chưa hoàn thành):**"

    if not tasks:
        msg = f"🎉 Bạn không có công việc nào chưa hoàn thành"
        if filter_title:
            msg += f" (cho '{filter_title}')"
        msg += "!"
        await cl.Message(content=msg).send()
        return

    await cl.Message(content=title).send()
    
    fmt_dt = _fmt_dt or _default_fmt_dt
    
    for task in tasks:
        due_date_str = task['due_date']
        try:
            due_date_dt = dtparser.parse(due_date_str)
            due_date_str = fmt_dt(due_date_dt)
        except Exception:
            pass
            
        description = task.get('description')
        desc_str = f" - *{description}*" if description else ""
        
        msg_content = f"**{task['title']}** (Hạn: `{due_date_str}`){desc_str}"
        msg = cl.Message(content=msg_content)

        actions = [
            cl.Action(
                name="complete_task",
                payload={"task_id": task["id"], "message_id": msg.id},
                label="✅ Hoàn thành"
            ),
            cl.Action(
                name="delete_task",
                payload={"task_id": task["id"], "message_id": msg.id},
                label="🗑️ Xóa"
            )
        ]
        
        msg.actions = actions
        await msg.send()


async def ui_show_completed_tasks_legacy(user_id_str: str, get_tasks_fn):
    """
    Legacy function hiển thị completed tasks từ SQLite.
    Sẽ bị deprecated sau khi migrate hoàn toàn sang PostgreSQL.
    """
    if not user_id_str:
        await cl.Message(content="❌ Lỗi: Không tìm thấy user_id_str.").send()
        return

    tasks = await asyncio.to_thread(get_tasks_fn, user_id_str, status="completed")
    
    if not tasks:
        await cl.Message(content="📭 Bạn chưa hoàn thành công việc nào.").send()
        return

    await cl.Message(content=f"✅ **Danh sách {len(tasks)} công việc đã hoàn thành:**").send()
    
    fmt_dt = _fmt_dt or _default_fmt_dt
    
    for task in tasks:
        due_date_str = task['due_date']
        try:
            due_date_dt = dtparser.parse(due_date_str)
            due_date_str = fmt_dt(due_date_dt)
        except Exception:
            pass
            
        description = task.get('description')
        desc_str = f" - *{description}*" if description else ""
        
        msg_content = f"**[XONG] {task['title']}**{desc_str}"
        msg = cl.Message(content=msg_content)

        actions = [
            cl.Action(
                name="delete_task",
                payload={"task_id": task["id"], "message_id": msg.id},
                label="🗑️ Xóa"
            )
        ]
        
        msg.actions = actions
        await msg.send()
