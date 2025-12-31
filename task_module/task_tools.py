"""
Task Tools Module - Agent Tools cho Task Management
Di chuyển từ app.py để code dễ quản lý hơn
"""
import os
import sys
import asyncio
import json
from datetime import datetime
from typing import List, Optional, Dict, Any

import chainlit as cl
from langchain.tools import tool

# Thêm parent directory vào path để import các module khác
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Import task_manager từ cùng package
from task_module import task_manager as tm


# =========================================================
# HELPER FUNCTIONS (sẽ được inject từ app.py)
# =========================================================
_parse_when_to_dt = None
_search_users_by_name = None
_ask_user_selection = None


def set_helper_functions(parse_when_fn, search_users_fn, ask_selection_fn):
    """
    Inject helper functions từ app.py
    Gọi hàm này từ app.py sau khi import module
    """
    global _parse_when_to_dt, _search_users_by_name, _ask_user_selection
    _parse_when_to_dt = parse_when_fn
    _search_users_by_name = search_users_fn
    _ask_user_selection = ask_selection_fn


# =========================================================
# TASK AGENT TOOLS
# =========================================================

def get_task_tools(llm=None):
    """
    Trả về list các tools cho task management.
    Gọi hàm này từ setup_tools() trong app.py
    
    Args:
        llm: LLM instance để dùng cho auto-tagging
    
    Returns:
        List of tool functions
    """
    
    @tool
    async def tao_cong_viec(
        title: str,
        due_date: str,
        description: str = "",
        priority: str = "medium",
        tags: str = "",
        assigned_to_name: str = ""
    ) -> str:
        """
        ➕ TẠO CÔNG VIỆC MỚI
        
        Tạo task mới với đầy đủ thông tin.
        
        Args:
            title: Tiêu đề công việc (bắt buộc)
            due_date: Thời hạn (format: "2024-12-25 14:00" hoặc "ngày mai 3 giờ chiều")
            description: Mô tả chi tiết (optional)
            priority: "high", "medium", hoặc "low" (mặc định: medium)
            tags: Các tag phân loại, cách nhau bởi dấu phẩy (vd: "urgent, meeting")
            assigned_to_name: TÊN người được giao (VD: "Nguyễn Văn A") - hệ thống sẽ tự tìm email
        """
        user_email = cl.user_session.get("user_email")
        tool_llm = llm or cl.user_session.get("llm_logic")
        
        if not user_email:
            return "❌ Lỗi: Không tìm thấy user_email"
        if not tool_llm:
            return "❌ Lỗi: Không tìm thấy llm_logic"
        
        try:
            # 0. Handle assigned_to_name - Search users by name
            assigned_emails = None
            if assigned_to_name and _search_users_by_name and _ask_user_selection:
                # Check if already stored from action callback
                stored_emails = cl.user_session.get("selected_assigned_to")
                if stored_emails:
                    assigned_emails = stored_emails
                    cl.user_session.set("selected_assigned_to", None)  # Clear ngay
                    print(f"[Task Assign] Sử dụng email đã chọn: {assigned_emails}")
                else:
                    # Tách nhiều tên nếu có (dấu phẩy, "và", "and")
                    import re as re_module
                    name_parts = re_module.split(r'[,;]|\s+và\s+|\s+and\s+', assigned_to_name)
                    name_parts = [n.strip() for n in name_parts if n.strip()]
                    
                    # Tìm kiếm từng tên và kiểm tra có ambiguous không
                    unique_matches = []
                    ambiguous_names = []
                    all_candidates = []
                    seen_emails = set()
                    has_ambiguous = False
                    
                    for name_part in name_parts:
                        matched = await _search_users_by_name(name_part)
                        if matched:
                            if len(matched) == 1:
                                user = matched[0]
                                email = user.get('email', '')
                                if email and email not in seen_emails:
                                    unique_matches.append(user)
                                    seen_emails.add(email)
                            else:
                                has_ambiguous = True
                                ambiguous_names.append(name_part)
                            
                            for user in matched:
                                email = user.get('email', '')
                                if email not in seen_emails:
                                    all_candidates.append(user)
                    
                    if not has_ambiguous and len(unique_matches) == len(name_parts) and len(name_parts) > 0:
                        assigned_emails = ",".join([u['email'] for u in unique_matches])
                        names_display = ", ".join([f"**{u.get('name', u['email'])}**" for u in unique_matches])
                        await cl.Message(content=f"✅ Tự động gán cho: {names_display}").send()
                    elif has_ambiguous or unique_matches or all_candidates:
                        display_users = unique_matches.copy()
                        for u in all_candidates:
                            if u not in display_users:
                                display_users.append(u)
                        display_users = display_users[:10]
                        
                        if has_ambiguous:
                            ambiguous_msg = ", ".join(ambiguous_names)
                            await cl.Message(content=f"🔍 Tìm thấy nhiều người có tên '{ambiguous_msg}'. Vui lòng chọn đúng người:").send()
                        else:
                            await cl.Message(content=f"🔍 Tìm thấy {len(display_users)} người phù hợp với '{assigned_to_name}'. Vui lòng chọn:").send()
                        
                        pending_task_info = {
                            "title": title,
                            "due_date": due_date,
                            "description": description,
                            "priority": priority,
                            "tags": tags,
                            "assigned_to_name": assigned_to_name
                        }
                        cl.user_session.set("pending_task_creation", pending_task_info)
                        await _ask_user_selection(display_users, context="task", pending_task=pending_task_info)
                        return "⏳ Đang chờ bạn chọn người nhận..."
                    else:
                        await cl.Message(content=f"⚠️ Không tìm thấy user nào tên '{assigned_to_name}'. Vui lòng chọn thủ công.").send()
                        
                        try:
                            fallback_users = await asyncio.to_thread(tm.get_all_users)
                        except Exception as e:
                            fallback_users = []
                            print(f"❌ [Task Assign] Lỗi lấy danh sách user fallback: {e}")
                        
                        if fallback_users:
                            pending_task_info = {
                                "title": title,
                                "due_date": due_date,
                                "description": description,
                                "priority": priority,
                                "tags": tags,
                                "assigned_to_name": assigned_to_name
                            }
                            cl.user_session.set("pending_task_creation", pending_task_info)
                            await _ask_user_selection(fallback_users[:10], context="task", pending_task=pending_task_info)
                            return "⏳ Đang chờ bạn chọn người nhận..."
                        
                        await cl.Message(content="⚠️ Tạm thời chưa chọn được người nhận, task sẽ tạo không gán ai.").send()
            
            # 1. Parse due date
            if not _parse_when_to_dt:
                from dateutil import parser as date_parser
                due_datetime = date_parser.parse(due_date, fuzzy=True)
            else:
                due_datetime = await _parse_when_to_dt(due_date)
            
            # 2. Auto-extract tags from title using LLM
            tags_list = []
            if tags:
                tags_list = [t.strip() for t in tags.split(',') if t.strip()]
            else:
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

Chỉ trả về các tag (1-3 tag), cách nhau bởi dấu phẩy:"""
                    
                    llm_response = await tool_llm.ainvoke(extract_prompt)
                    tags_text = llm_response.content.strip()
                    tags_list = [t.strip() for t in tags_text.split(',') if t.strip()][:3]
                    print(f"[Auto-Tags] Extracted from '{title}': {tags_list}")
                except Exception as e:
                    print(f"[Auto-Tags] Failed to extract: {e}")
                    tags_list = []
            
            # 3. Create task
            task_id = await asyncio.to_thread(
                tm.create_task,
                user_email=user_email,
                title=title,
                description=description or None,
                due_date=due_datetime,
                priority=priority.lower(),
                tags=tags_list,
                assigned_to=assigned_emails if assigned_emails else None,
                assigned_by=user_email
            )
            
            # 4. Gửi notification cho users được giao task (nếu có)
            if assigned_emails and task_id:
                try:
                    from api_server import send_assignment_notification
                    
                    await asyncio.to_thread(
                        send_assignment_notification,
                        task_id=task_id,
                        task_title=title,
                        task_description=description,
                        assigned_emails=assigned_emails,
                        assigned_by_email=user_email
                    )
                    print(f"[Task Create] Đã gửi notification cho: {assigned_emails}")
                except Exception as e:
                    print(f"[Task Create] Lỗi gửi notification: {e}")
            
            # 5. Display confirmation
            assigned_info = f"\n👥 Giao cho: {assigned_emails}" if assigned_emails else ""
            await cl.Message(
                content=f"✅ **Đã tạo công việc #{task_id}**\n\n"
                       f"📋 **{title}**\n"
                       f"⏰ Hạn: {due_datetime.strftime('%d/%m/%Y %H:%M')}\n"
                       f"🎯 Priority: {priority.upper()}\n"
                       f"🏷️ Tags: {', '.join(tags_list) if tags_list else 'None'}"
                       f"{assigned_info}"
            ).send()
            
            return f"✅ Công việc #{task_id} đã được tạo: {title}"
            
        except Exception as e:
            return f"❌ Lỗi khi tạo công việc: {e}"
    
    @tool
    async def danh_dau_hoan_thanh(task_id: int) -> str:
        """
        ✅ ĐÁNH DẤU CÔNG VIỆC HOÀN THÀNH
        
        Args:
            task_id: ID của công việc cần đánh dấu hoàn thành
        """
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy user_email"
        
        try:
            success = await asyncio.to_thread(
                tm.complete_task,
                task_id=task_id,
                user_email=user_email
            )
            
            if success:
                await cl.Message(content=f"✅ Đã hoàn thành công việc #{task_id}").send()
                return f"✅ Task #{task_id} đã được đánh dấu hoàn thành"
            else:
                return f"❌ Không tìm thấy task #{task_id} hoặc bạn không có quyền"
                
        except Exception as e:
            return f"❌ Lỗi: {e}"
    
    @tool
    async def xoa_cong_viec(task_id: int) -> str:
        """
        🗑️ XÓA CÔNG VIỆC
        
        Args:
            task_id: ID của công việc cần xóa
        """
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy user_email"
        
        try:
            success = await asyncio.to_thread(
                tm.delete_task,
                task_id=task_id,
                user_email=user_email
            )
            
            if success:
                await cl.Message(content=f"🗑️ Đã xóa công việc #{task_id}").send()
                return f"✅ Task #{task_id} đã được xóa"
            else:
                return f"❌ Không tìm thấy task #{task_id} hoặc bạn không có quyền"
                
        except Exception as e:
            return f"❌ Lỗi: {e}"
    
    @tool
    async def sua_cong_viec(
        task_id: int,
        title: str = None,
        description: str = None,
        due_date: str = None,
        priority: str = None,
        tags: str = None
    ) -> str:
        """
        ✏️ SỬA CÔNG VIỆC
        
        Cập nhật thông tin công việc. Chỉ cần truyền các field muốn thay đổi.
        
        Args:
            task_id: ID của công việc cần sửa (bắt buộc)
            title: Tiêu đề mới (optional)
            description: Mô tả mới (optional)
            due_date: Thời hạn mới (format: "2024-12-25 14:00" hoặc "ngày mai 3 giờ chiều")
            priority: "high", "medium", hoặc "low" (optional)
            tags: Các tag mới, cách nhau bởi dấu phẩy (optional)
        """
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy user_email"
        
        try:
            # Parse due date if provided
            due_datetime = None
            if due_date:
                if _parse_when_to_dt:
                    due_datetime = await _parse_when_to_dt(due_date)
                else:
                    from dateutil import parser as date_parser
                    try:
                        due_datetime = date_parser.parse(due_date, fuzzy=True)
                    except:
                        pass
            
            # Parse tags if provided
            tags_list = None
            if tags:
                tags_list = [t.strip() for t in tags.split(',') if t.strip()]
            
            # Update task
            success = await asyncio.to_thread(
                tm.update_task,
                task_id=task_id,
                user_email=user_email,
                title=title,
                description=description,
                due_date=due_datetime,
                priority=priority.lower() if priority else None,
                tags=tags_list
            )
            
            if success:
                update_msg = f"✅ **Đã cập nhật công việc #{task_id}**\n\n"
                if title: update_msg += f"📝 Tiêu đề: {title}\n"
                if description: update_msg += f"📄 Mô tả: {description}\n"
                if due_datetime: update_msg += f"⏰ Hạn: {due_datetime.strftime('%d/%m/%Y %H:%M')}\n"
                if priority: update_msg += f"🎯 Priority: {priority.upper()}\n"
                if tags_list: update_msg += f"🏷️ Tags: {', '.join(tags_list)}\n"
                
                await cl.Message(content=update_msg).send()
                return f"✅ Task #{task_id} đã được cập nhật"
            else:
                return f"❌ Không tìm thấy task #{task_id} hoặc không có gì thay đổi"
                
        except Exception as e:
            return f"❌ Lỗi khi sửa công việc: {e}"
    
    @tool
    async def xem_danh_sach_cong_viec(filter_status: str = "uncompleted") -> str:
        """
        📋 XEM DANH SÁCH CÔNG VIỆC
        Hiển thị tasks dưới dạng bảng tương tác với UI element.
        
        filter_status: "uncompleted" (Chưa hoàn thành - mặc định), "completed" (Đã xong), hoặc "all" (Tất cả)
        """
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy user_email"
        
        try:
            # Map filter_status to PostgreSQL status values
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
            
            # Get stats
            stats = await asyncio.to_thread(tm.get_task_stats, user_email)
            
            if not tasks:
                return f"📭 Không có công việc nào ({filter_status})"
            
            # Prepare data for CustomElement
            tasks_data = []
            for task in tasks:
                due_date = task.get('due_date')
                if due_date and isinstance(due_date, datetime):
                    due_date_str = due_date.strftime('%d/%m/%Y %H:%M')
                else:
                    due_date_str = str(due_date) if due_date else ''
                
                # Get acknowledgments for this task
                task_id = task['id']
                acknowledgments = []
                try:
                    acks = await asyncio.to_thread(tm.get_acknowledgment_status, task_id)
                    acknowledgments = acks if acks else []
                except Exception as e:
                    print(f"[Task Display] Error fetching acks for task {task_id}: {e}")
                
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
            
            # Send CustomElement
            await cl.Message(
                content=f"📋 **Tìm thấy {len(tasks)} công việc ({filter_status})**",
                elements=[
                    cl.CustomElement(
                        name="TaskGrid",
                        props={
                            "title": f"📋 Danh sách công việc ({filter_status})",
                            "tasks": tasks_data,
                            "stats": stats,
                            "currentUserEmail": user_email,
                            "apiBaseUrl": ""  # Empty string = relative path for nginx proxy
                        }
                    )
                ]
            ).send()
            
            return f"✅ Đã hiển thị {len(tasks)} công việc trong grid tương tác"
            
        except Exception as e:
            return f"❌ Lỗi: {e}"
    
    @tool
    async def xem_thong_ke_cong_viec() -> str:
        """
        📊 XEM THỐNG KÊ CÔNG VIỆC
        
        Hiển thị tổng quan về tasks của bạn.
        """
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy user_email"
        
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
            return "✅ Đã hiển thị thống kê công việc"
            
        except Exception as e:
            return f"❌ Lỗi: {e}"

    @tool
    async def xac_nhan_nhan_viec(task_id: int) -> str:
        """
        ✅ XÁC NHẬN NHẬN CÔNG VIỆC
        
        Xác nhận rằng bạn đã nhận và sẽ thực hiện công việc được giao.
        
        Args:
            task_id: ID của công việc cần xác nhận
        """
        user_email = cl.user_session.get("user_email")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy user_email"
        
        try:
            success = await asyncio.to_thread(
                tm.acknowledge_task,
                task_id=task_id,
                user_email=user_email
            )
            
            if success:
                # Get task info
                task = await asyncio.to_thread(tm.get_task_by_id, task_id)
                if task:
                    await cl.Message(
                        content=f"✅ **Đã xác nhận nhận công việc #{task_id}**\n\n"
                               f"📋 {task.get('title', 'Untitled')}\n"
                               f"⏰ Hạn: {task.get('due_date', 'N/A')}\n\n"
                               f"💡 _Task đang ở trạng thái 'Đang thực hiện'_"
                    ).send()
                else:
                    await cl.Message(content=f"✅ Đã xác nhận nhận công việc #{task_id}").send()
                return f"✅ Task #{task_id} đã được xác nhận"
            else:
                return f"❌ Không tìm thấy task #{task_id} hoặc bạn không có quyền xác nhận"
                
        except Exception as e:
            return f"❌ Lỗi: {e}"
    
    # Return all tools
    return [
        tao_cong_viec,
        danh_dau_hoan_thanh,
        xoa_cong_viec,
        sua_cong_viec,
        xem_danh_sach_cong_viec,
        xem_thong_ke_cong_viec,
        xac_nhan_nhan_viec
    ]
