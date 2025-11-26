"""
Task Management Tools
- execute_xem_danh_sach_cong_viec: Xem danh sách công việc
- execute_tao_cong_viec: Tạo công việc mới
- execute_danh_dau_hoan_thanh: Đánh dấu công việc hoàn thành
"""

import asyncio
from datetime import datetime
from typing import Optional

# Import managers
import task_manager as tm

# Import helpers
from core_logic.helpers import parse_when_to_dt


async def execute_xem_danh_sach_cong_viec(ctx, filter_status: str = "uncompleted") -> dict:
    """📋 XEM DANH SÁCH CÔNG VIỆC"""
    try:
        # Get tasks
        if filter_status == "uncompleted":
            all_tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=ctx.user_email,
                status=None
            )
            tasks = [t for t in all_tasks if t.get("status") != "completed"]
        elif filter_status == "completed":
            tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=ctx.user_email,
                status="completed"
            )
        else:
            tasks = await asyncio.to_thread(
                tm.get_tasks,
                user_email=ctx.user_email,
                status=None
            )
        
        if not tasks:
            return {
                "type": "text",
                "content": f"📭 Không có công việc nào ({filter_status})",
                "success": True
            }
        
        # Get stats
        stats = await asyncio.to_thread(tm.get_task_stats, ctx.user_email)
        
        # Prepare data for grid
        tasks_data = []
        for task in tasks:
            due_date = task.get('due_date')
            if due_date and isinstance(due_date, datetime):
                due_date_str = due_date.strftime('%d/%m/%Y %H:%M')
            else:
                due_date_str = str(due_date) if due_date else ''
            
            tasks_data.append({
                "id": task['id'],
                "title": task['title'],
                "description": task.get('description', ''),
                "due_date": due_date_str,
                "priority": task.get('priority', 'medium'),
                "tags": task.get('tags', []),
                "is_completed": task.get('is_completed', False),
                "recurrence_rule": task.get('recurrence_rule', ''),
                "assigned_to": task.get('assigned_to', ''),
                "user_email": ctx.user_email,
                "acknowledgments": []
            })
        
        # Return grid data (app.py sẽ convert thành CustomElement)
        return {
            "type": "grid",
            "content": f"📋 **Tìm thấy {len(tasks)} công việc ({filter_status})**",
            "grid_type": "TaskGrid",
            "grid_props": {
                "title": f"📋 Danh sách công việc ({filter_status})",
                "tasks": tasks_data,
                "stats": stats
            },
            "success": True
        }
    
    except Exception as e:
        return {
            "type": "text",
            "content": f"❌ Lỗi: {e}",
            "success": False,
            "error": str(e)
        }


async def execute_tao_cong_viec(
    ctx,
    title: str,
    due_date: str,
    description: str = "",
    priority: str = "medium",
    tags: str = "",
    assigned_to_email: str = ""  # Simplified: nhận trực tiếp email thay vì tên
) -> dict:
    """
    ➕ TẠO CÔNG VIỆC MỚI (Simplified for API)
    
    Simplified version - không có UI interaction, nhận trực tiếp email.
    """
    try:
        # 1. Parse due date using LLM
        due_datetime = await parse_when_to_dt(due_date, ctx.llm_logic)
        
        # 2. Auto-extract tags from title using LLM
        tags_list = []
        if tags:
            # User provided tags
            tags_list = [t.strip() for t in tags.split(',') if t.strip()]
        else:
            # Auto-extract using LLM
            try:
                extract_prompt = f"""
Phân tích tiêu đề công việc sau và xác định DANH MỤC (category) chính của nó.
Chỉ trả về 1-3 tag ngắn gọn để PHÂN LOẠI công việc, KHÔNG phải từ khóa chi tiết.

Các danh mục gợi ý:
- Cá nhân (personal): việc cá nhân, sức khỏe, học tập
- Gia đình (family): con cái, bố mẹ, họ hàng
- Công việc (work): dự án, họp, báo cáo, deadline
- Khách hàng (customer): họp khách, gặp đối tác
- Tài chính (finance): thanh toán, hóa đơn, ngân hàng
- Mua sắm (shopping): đi chợ, mua đồ
- Sự kiện (event): sinh nhật, lễ hội, tiệc

Tiêu đề: {title}

Ví dụ:
- "Họp khách hàng ABC về dự án X" → work, customer
- "Nộp báo cáo tháng 11" → work
- "Đi học lúc 10h" → personal
- "Cho con đi học" → family
- "Thanh toán tiền điện" → finance
- "Đi chợ mua rau" → shopping

Chỉ trả về các tag (1-3 tag), cách nhau bởi dấu phẩy:"""
                
                llm_response = await ctx.llm_logic.ainvoke(extract_prompt)
                tags_text = llm_response.content.strip()
                tags_list = [t.strip() for t in tags_text.split(',') if t.strip()][:3]  # Max 3 tags
                print(f"[Auto-Tags] Extracted from '{title}': {tags_list}")
            except Exception as e:
                print(f"[Auto-Tags] Failed to extract: {e}")
                tags_list = []
        
        # 3. Create task
        task_id = await asyncio.to_thread(
            tm.create_task,
            user_email=ctx.user_email,
            title=title,
            description=description or None,
            due_date=due_datetime,
            priority=priority.lower(),
            tags=tags_list,
            assigned_to=assigned_to_email if assigned_to_email else None,
            assigned_by=ctx.user_email
        )
        
        # 4. Return success message
        assigned_info = f"\n👥 Giao cho: {assigned_to_email}" if assigned_to_email else ""
        
        return {
            "type": "text",
            "content": (
                f"✅ **Đã tạo công việc #{task_id}**\n\n"
                f"📋 **{title}**\n"
                f"⏰ Hạn: {due_datetime.strftime('%d/%m/%Y %H:%M')}\n"
                f"🎯 Priority: {priority.upper()}\n"
                f"🏷️ Tags: {', '.join(tags_list) if tags_list else 'None'}"
                f"{assigned_info}"
            ),
            "success": True,
            "task_id": task_id
        }
        
    except Exception as e:
        return {
            "type": "text",
            "content": f"❌ Lỗi tạo công việc: {e}",
            "success": False,
            "error": str(e)
        }


async def execute_danh_dau_hoan_thanh(ctx, task_id: int) -> dict:
    """✅ ĐÁNH DẤU CÔNG VIỆC HOÀN THÀNH"""
    try:
        # Mark task as completed
        success = await asyncio.to_thread(
            tm.complete_task,
            task_id=task_id,
            user_email=ctx.user_email
        )
        
        if success:
            return {
                "type": "text",
                "content": f"✅ Đã đánh dấu task #{task_id} hoàn thành!",
                "success": True
            }
        else:
            return {
                "type": "text",
                "content": f"⚠️ Không tìm thấy task #{task_id}",
                "success": False
            }
            
    except Exception as e:
        return {
            "type": "text",
            "content": f"❌ Lỗi: {e}",
            "success": False,
            "error": str(e)
        }
