"""
Core Logic Engine - Orchestrator for agent-based message processing.

This module contains:
- CleanAgentExecutor: Custom agent executor that returns tool output directly
- CoreLogicEngine: Main orchestrator for building and running the agent
- process_message_for_user(): Helper function for API/UI integration

Author: AI Assistant
Date: 2024-11-21
"""

import json
import asyncio
from datetime import datetime
from typing import Optional

# LangChain imports
from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.tools import tool

# Internal imports
from .context import UserContext
from .executor import ToolExecutor
from .helpers import detect_shared_intent

# Timezone
import pytz
VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")


# ============================================================================
# CLEAN AGENT EXECUTOR - Returns tool output directly
# ============================================================================

class CleanAgentExecutor(AgentExecutor):
    """
    AgentExecutor tùy chỉnh: TRẢ THẲNG kết quả từ tool, không qua LLM processing
    
    Copy từ app.py line 4764
    """
    async def ainvoke(self, input_data: dict, **kwargs):
        # Gộp kwargs để đảm bảo max_iterations được set
        merged_kwargs = {"max_iterations": 2, **kwargs}
        
        result = await super().ainvoke(input_data, **merged_kwargs)
        steps = result.get("intermediate_steps") or []
        
        # DEBUG: Log intermediate steps
        import sys
        print(f"[CleanAgentExecutor] intermediate_steps count: {len(steps)}", flush=True)
        sys.stdout.flush()
        for i, step in enumerate(steps):
            if isinstance(step, tuple) and len(step) > 1:
                obs_preview = step[1][:200] if isinstance(step[1], str) else str(step[1])[:200]
                print(f"[CleanAgentExecutor] Step {i}: {obs_preview}", flush=True)
                sys.stdout.flush()
        
        # Luôn ưu tiên kết quả tool (obs) nếu có
        if steps and isinstance(steps[-1], tuple) and len(steps[-1]) > 1:
            obs = steps[-1][1] 
            if isinstance(obs, str) and obs.strip():
                print(f"[CleanAgentExecutor] ✅ Returning tool observation: {obs[:200]}...", flush=True)
                sys.stdout.flush()
                return {"output": obs.strip()} 
        
        print(f"[CleanAgentExecutor] ⚠️ Fallback to original output", flush=True)
        sys.stdout.flush()
        return {"output": result.get("output", "⚠️ Không có phản hồi.")}


# ============================================================================
# CORE LOGIC ENGINE - Orchestrator
# ============================================================================

class CoreLogicEngine:
    """
    Core Logic Engine - Xử lý message với full agent capabilities.
    
    Usage từ Chainlit:
        context = UserContext(user_email=..., llm_logic=..., ...)
        engine = CoreLogicEngine(context)
        result = await engine.process_message("tôi thích ăn gì?")
        # result = {"type": "text", "content": "...", ...}
    
    Usage từ API:
        context = UserContext(user_email=request.json["user_email"])
        engine = CoreLogicEngine(context)
        result = await engine.process_message(request.json["message"])
        return jsonify(result)
    """
    
    def __init__(self, context: UserContext):
        self.ctx = context
        self.tool_executor = ToolExecutor(context)
        self.agent_executor = None
    
    async def _build_agent(self) -> AgentExecutor:
        """Build agent với simplified tools (sẽ expand sau)"""
        
        # Wrap ToolExecutor methods thành LangChain @tool
        @tool  # BỎ return_direct - để CleanAgentExecutor xử lý
        async def hoi_thong_tin(cau_hoi: str):
            """📚 HỎI THÔNG TIN - Tìm kiếm trong bộ nhớ RAG
            
            ✅ SỬ DỤNG KHI:
            - User hỏi thông tin: "user pass của...", "thông tin về...", "IP của..."
            - User nhập từ khóa ngắn: "10.1.2.200", "mật khẩu wifi", "quy trình"
            - User muốn tìm kiếm bất cứ thứ gì
            
            ❌ KHÔNG DÙNG KHI:
            - User muốn LƯU thông tin (phải có từ "lưu", "nhớ", "save")
            """
            result = await self.tool_executor.execute_hoi_thong_tin(cau_hoi)
            # Tool phải return string, không phải dict
            tool_response = result.get("content", "Không có kết quả")
            print(f"[TOOL hoi_thong_tin] Response: {tool_response[:200]}...")
            return tool_response
        
        @tool
        async def luu_thong_tin(noi_dung: str, fact_key: str = None, fact_label: str = None, is_shared: bool = False):
            """💾 LƯU THÔNG TIN vào bộ nhớ
            
            Args:
                noi_dung: Nội dung cần lưu
                fact_key: Khóa phân loại (optional, auto-detect nếu None)
                fact_label: Nhãn hiển thị (optional, auto-detect nếu None)
                is_shared: True = Lưu chung cho tất cả users, False = Lưu riêng (mặc định)
            
            ⚠️ CHỈ SỬ DỤNG KHI:
            - User có ý định LƯU rõ ràng: "lưu lại...", "nhớ rằng...", "save..."
            - User paste một đoạn văn bản DÀI/CẤU TRÚC (log, config, code) để lưu
            
            ❌ KHÔNG DÙNG KHI:
            - User hỏi hoặc nhập từ khóa ngắn (dùng hoi_thong_tin)
            
            ✅ PHÁT HIỆN is_shared TỰ ĐỘNG:
            - "lưu chung", "lưu cho tất cả" → is_shared=True
            - "data chung", "thông tin chung" → is_shared=True
            - Không có từ khóa → is_shared=False (lưu riêng)
            """
            # FORCE is_shared if detected in message
            if getattr(self.ctx, 'is_shared_current_message', False):
                is_shared = True
                print(f"[luu_thong_tin] 🔒 FORCING is_shared=True from context")
            
            result = await self.tool_executor.execute_luu_thong_tin(noi_dung, fact_key, fact_label, is_shared)
            return result.get("content", "Lỗi")
        
        @tool
        async def xem_danh_sach_cong_viec(filter_status: str = "uncompleted"):
            """📋 XEM DANH SÁCH CÔNG VIỆC"""
            result = await self.tool_executor.execute_xem_danh_sach_cong_viec(filter_status)
            return result.get("content", "Không có công việc")
        
        @tool
        async def tao_cong_viec(
            title: str,
            due_date: str,
            description: str = "",
            priority: str = "medium",
            tags: str = "",
            assigned_to_email: str = ""
        ):
            """➕ TẠO CÔNG VIỆC MỚI
            
            Args:
                title: Tiêu đề công việc (bắt buộc)
                due_date: Thời hạn ("2024-12-25 14:00" hoặc "ngày mai 3 giờ chiều")
                description: Mô tả chi tiết (optional)
                priority: "high", "medium", hoặc "low" (mặc định: medium)
                tags: Các tag, cách nhau bởi dấu phẩy (vd: "urgent, meeting")
                assigned_to_email: Email người được giao (optional)
            """
            result = await self.tool_executor.execute_tao_cong_viec(
                title, due_date, description, priority, tags, assigned_to_email
            )
            return result.get("content", "Lỗi tạo task")
        
        @tool
        async def danh_dau_hoan_thanh(task_id: int):
            """✅ ĐÁNH DẤU CÔNG VIỆC HOÀN THÀNH
            
            Args:
                task_id: ID của công việc cần đánh dấu hoàn thành
            """
            result = await self.tool_executor.execute_danh_dau_hoan_thanh(task_id)
            return result.get("content", "Lỗi")
        
        @tool
        async def tim_kiem_file(tu_khoa: str):
            """🔍 TÌM KIẾM FILE theo tên
            
            Args:
                tu_khoa: Tên file hoặc từ khóa cần tìm
            
            ✅ SỬ DỤNG KHI:
            - "tìm file báo cáo"
            - "cho tôi file có tên 2024"
            - "file ds 2022"
            
            ❌ KHÔNG SỬ DỤNG KHI:
            - Hỏi về nội dung/chủ đề (dùng hoi_thong_tin)
            - Xem tất cả file (dùng xem_danh_sach_file)
            """
            result = await self.tool_executor.execute_tim_kiem_file(tu_khoa)
            
            # Format response cho agent
            if result.get("success"):
                file_data = result.get("file_data", {})
                return f"{result['content']}\n📄 File: {file_data.get('original_name')}\n🔗 URL: {file_data.get('file_url')}"
            else:
                return result.get("content", "Không tìm thấy file")
        
        @tool
        async def xoa_file(tu_khoa: str):
            """🗑️ XÓA FILE theo tên
            
            Args:
                tu_khoa: Tên file hoặc từ khóa để xác định file cần xóa
            
            ✅ SỬ DỤNG KHI:
            - "xóa file báo cáo 2024"
            - "xóa ảnh du lịch"
            - "delete file ds 2022"
            
            Tìm file theo tên và xóa cả metadata lẫn file vật lý.
            """
            result = await self.tool_executor.execute_xoa_file(tu_khoa)
            return result.get("content", "Lỗi khi xóa file")
        
        @tool
        async def luu_file(
            file_path: str,
            original_name: str,
            user_note: str = "",
            fact_key: str = "",
            fact_label: str = "",
            process_content: bool = True
        ):
            """💾 LƯU FILE vào hệ thống (upload)
            
            Args:
                file_path: Đường dẫn file tạm (từ API upload)
                original_name: Tên file gốc
                user_note: Ghi chú của user (tùy chọn)
                fact_key: Khóa phân loại (tùy chọn, auto-classify nếu rỗng)
                fact_label: Nhãn hiển thị (tùy chọn)
                process_content: True = xử lý nội dung, False = chỉ lưu metadata
            
            ⚠️ NOTE: Tool này chủ yếu được gọi từ API endpoint, không phải từ chat.
            """
            result = await self.tool_executor.execute_luu_file(
                file_path, original_name, user_note, fact_key, fact_label, process_content
            )
            
            if result.get("success"):
                return result.get("content", "Đã lưu file")
            else:
                return result.get("content", "Lỗi khi lưu file")
        
        @tool
        async def xem_ghi_chu(limit: int = 50):
            """📝 XEM GHI CHÚ - Liệt kê danh sách ghi chú đã lưu
            
            Args:
                limit: Số lượng ghi chú tối đa (mặc định 50)
            
            ✅ SỬ DỤNG KHI:
            - "xem ghi chú"
            - "cho tôi xem notes"
            - "danh sách ghi chú"
            - "có ghi chú nào không"
            
            Trả về danh sách ghi chú của user, mới nhất lên đầu.
            """
            result = await self.tool_executor.execute_xem_ghi_chu(limit=limit)
            return result.get("content", "Không có ghi chú")
        
        @tool
        async def tao_ghi_chu(content: str, fact_key: str = "", fact_label: str = "", is_shared: bool = False):
            """📝 TẠO GHI CHÚ - Lưu ghi chú mới
            
            Args:
                content: Nội dung ghi chú cần lưu
                fact_key: Khóa phân loại (optional, sẽ tự động classify nếu rỗng)
                fact_label: Nhãn hiển thị (optional)
                is_shared: True = Lưu chung cho tất cả users, False = Lưu riêng (mặc định)
            
            ✅ SỬ DỤNG KHI:
            - "tạo ghi chú..."
            - "lưu note..."
            - "ghi nhớ..."
            - "ghi chú rằng..."
            
            ✅ PHÁT HIỆN is_shared TỰ ĐỘNG:
            - "tạo ghi chú chung", "lưu note cho tất cả" → is_shared=True
            - Không có từ khóa → is_shared=False (lưu riêng)
            
            KHÔNG dùng cho:
            - Lưu thông tin phức tạp/dài → dùng luu_thong_tin
            - Tạo task/công việc → dùng tao_cong_viec
            """
            # FORCE is_shared if detected in message
            if getattr(self.ctx, 'is_shared_current_message', False):
                is_shared = True
                print(f"[tao_ghi_chu] 🔒 FORCING is_shared=True from context")
            
            result = await self.tool_executor.execute_tao_ghi_chu(content, fact_key, fact_label, is_shared)
            return result.get("content", "Đã lưu ghi chú")
        
        @tool
        async def xoa_ghi_chu(note_query: str):
            """🗑️ XÓA GHI CHÚ - Tìm và xóa ghi chú
            
            Args:
                note_query: Nội dung/từ khóa để tìm ghi chú cần xóa
            
            ✅ SỬ DỤNG KHI:
            - "xóa ghi chú..."
            - "xóa note..."
            - "xóa thông tin..."
            
            Tool sẽ tìm ghi chú khớp với query bằng vector search,
            sau đó xóa ghi chú đầu tiên tìm được.
            """
            result = await self.tool_executor.execute_xoa_ghi_chu(note_query)
            return result.get("content", "Không thể xóa ghi chú")
        
        @tool
        async def tao_loi_nhac(noi_dung_nhac: str, thoi_gian: str, escalate: bool = False):
            """⏰ TẠO LỜI NHẮC - Lên lịch nhắc nhở/thông báo
            
            Args:
                noi_dung_nhac: Nội dung nhắc nhở
                thoi_gian: Thời gian nhắc (VD: "ngày mai 10h", "mỗi 30 giây", "hàng ngày 8h", "thứ 2 hàng tuần 9h")
                escalate: Bật chế độ leo thang (lặp lại nếu không xác nhận) - mặc định False
            
            ✅ SỬ DỤNG KHI:
            - "nhắc tôi...", "tạo lời nhắc...", "đặt lịch nhắc..."
            - "reminder...", "schedule notification..."
            
            HỖ TRỢ:
            - Nhắc 1 lần: "ngày mai 10h", "25/12 8h30"
            - Nhắc lặp: "mỗi 30 giây", "mỗi 5 phút", "every 1 hour"
            - Nhắc định kỳ: "hàng ngày 8h", "thứ 2 hàng tuần 9h"
            - Leo thang: escalate=True
            """
            result = await self.tool_executor.execute_tao_loi_nhac(noi_dung_nhac, thoi_gian, escalate)
            return result.get("content", "Đã tạo lời nhắc")
        
        @tool
        async def xem_loi_nhac():
            """📋 XEM LỜI NHẮC - Xem danh sách lời nhắc đang chờ
            
            ✅ SỬ DỤNG KHI:
            - "xem lời nhắc", "xem các nhắc nhở", "list reminders"
            - "có nhắc nhở nào không?", "nhắc nhở của tôi"
            
            Trả về danh sách tất cả lời nhắc đang active của user.
            """
            result = await self.tool_executor.execute_xem_loi_nhac()
            return result.get("content", "Không có lời nhắc nào")
        
        @tool
        async def xoa_loi_nhac(noi_dung_nhac_nho: str):
            """🗑️ XÓA LỜI NHẮC - Tìm và xóa lời nhắc
            
            Args:
                noi_dung_nhac_nho: Nội dung/từ khóa để tìm lời nhắc cần xóa
            
            ✅ SỬ DỤNG KHI:
            - "xóa lời nhắc...", "hủy nhắc nhở...", "delete reminder..."
            - "xóa lịch nhắc...", "cancel notification..."
            
            Tool sẽ tìm tất cả lời nhắc khớp với query và xóa chúng.
            """
            result = await self.tool_executor.execute_xoa_loi_nhac(noi_dung_nhac_nho)
            return result.get("content", "Không thể xóa lời nhắc")
        
        @tool
        async def tim_san_pham(tu_khoa: str, limit: int = 20):
            """🛍️ TÌM SẢN PHẨM - Tìm kiếm sản phẩm trong hệ thống OCRM (SELL mode)
            
            Args:
                tu_khoa: Từ khóa tìm kiếm (tên hoặc mã sản phẩm)
                limit: Số lượng sản phẩm tối đa (mặc định 20)
            
            ✅ SỬ DỤNG KHI:
            - "tìm sản phẩm...", "search product..."
            - "có máy cắt cỏ nào không?", "tìm máy khoan"
            - "sản phẩm máy bơm", "tìm máy hàn"
            - "cho tôi xem máy cắt", "list máy phát điện"
            
            ❌ CHỈ DÙNG TRONG SELL MODE
            
            Tool sẽ tìm trong hệ thống OCRM và trả về danh sách sản phẩm
            với thông tin: tên, mã, giá, tồn kho.
            """
            result = await self.tool_executor.execute_tim_san_pham(tu_khoa, limit)
            return result.get("content", "Không tìm thấy sản phẩm")
        
        # Build agent
        tools = [
            hoi_thong_tin, 
            luu_thong_tin,  # Lưu ghi chú/thông tin (logic gốc từ appold.py)
            xem_danh_sach_cong_viec, 
            tao_cong_viec, 
            danh_dau_hoan_thanh, 
            tim_kiem_file, 
            xoa_file, 
            luu_file,
            xem_ghi_chu,  # Đã enable
            tao_ghi_chu,  # Đã enable
            xoa_ghi_chu,  # CÓ trong appold.py
            tao_loi_nhac,
            xem_loi_nhac,
            xoa_loi_nhac,
            tim_san_pham  # SELL mode tool
        ]
        
        system_prompt = """
Bạn là trợ lý AI thông minh.

**NGUYÊN TẮC:**
1. LUÔN gọi tool phù hợp - KHÔNG trả lời trực tiếp
2. Phân tích ý định user cẩn thận
3. SAU KHI TOOL TRẢ VỀ → TRẢ THẲNG KẾT QUẢ, KHÔNG THÊM/BỚT/SỬA

**CÁC TOOL:**
- hoi_thong_tin: Tìm kiếm/hỏi thông tin trong bộ nhớ
- luu_thong_tin: Lưu thông tin phức tạp/dài vào bộ nhớ (RAG)
- xem_ghi_chu: Xem danh sách ghi chú đã lưu
- tao_ghi_chu: Tạo ghi chú ngắn/đơn giản
- xoa_ghi_chu: Xóa ghi chú theo nội dung
- xem_danh_sach_cong_viec: Xem tasks
- tao_cong_viec: Tạo task mới
- danh_dau_hoan_thanh: Đánh dấu task hoàn thành
- tim_kiem_file: Tìm file theo tên
- xoa_file: Xóa file theo tên
- luu_file: Upload/lưu file mới (thường từ API)
- tao_loi_nhac: Tạo lời nhắc/nhắc nhở
- xem_loi_nhac: Xem danh sách lời nhắc
- xoa_loi_nhac: Xóa lời nhắc theo nội dung
- tim_san_pham: Tìm sản phẩm trong OCRM (SELL mode only)

**GHI CHÚ VÀ THÔNG TIN:**
- "xem ghi chú", "list notes" → xem_ghi_chu
- "tạo ghi chú", "lưu note" → tao_ghi_chu
- "lưu thông tin", "nhớ rằng [nội dung dài]" → luu_thong_tin
- "xóa ghi chú", "xóa thông tin" → xoa_ghi_chu
- "tìm", "hỏi", "có thông tin gì", "user pass...", "10.1.2..." → hoi_thong_tin

⚠️ QUAN TRỌNG:
- Nếu user chỉ nhập một cụm từ ngắn (VD: "10.1.2.200", "mật khẩu wifi") → GỌI hoi_thong_tin
- CHỈ gọi luu_thong_tin khi có từ khóa "lưu", "nhớ", "save" HOẶC nội dung rất dài.

**PHÁT HIỆN DATA CHUNG (is_shared):**
Khi user nói:
- "lưu chung", "lưu cho tất cả", "data chung", "thông tin chung"
- "save chung", "shared", "for all users", "công khai"
→ GỌI tool với is_shared=True

Ví dụ:
- "lưu chung: văn phòng đóng cửa 25/12" → luu_thong_tin(is_shared=True)
- "tạo ghi chú chung: meeting room bị hỏng" → tao_ghi_chu(is_shared=True)
- "lưu số điện thoại IT support cho mọi người: 0909..." → luu_thong_tin(is_shared=True)

⚠️ QUAN TRỌNG: 
- Khi tool trả về kết quả → REPEAT NGUYÊN VĂN kết quả đó
- KHÔNG nói "tôi không thể cung cấp"
- KHÔNG che giấu thông tin từ tool
- Tool đã tìm được → TRẢ NGAY!
"""
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])
        
        agent = create_openai_tools_agent(
            llm=self.ctx.llm_logic,
            tools=tools,
            prompt=prompt,
        )
        
        agent_executor = CleanAgentExecutor(  # ← SỬ DỤNG CleanAgentExecutor thay vì AgentExecutor
            agent=agent,
            tools=tools,
            verbose=True,
            handle_parsing_errors=True,
            return_intermediate_steps=True,
            max_iterations=3
        )
        
        print(f"✅ [CoreEngine] Agent built with {len(tools)} tools")
        return agent_executor
    
    async def process_message(self, user_message: str) -> dict:
        """
        Xử lý message với full agent logic.
        
        Returns:
            {
                "success": True/False,
                "type": "text" | "actions" | "grid",
                "content": "...",
                "response": "...",  # Alias for content
                "intermediate_steps": [...],
                "tool_used": "...",
                ...
            }
        """
        try:
            # Build agent nếu chưa có
            if self.agent_executor is None:
                self.agent_executor = await self._build_agent()
            
            print(f"[CoreEngine] Processing: '{user_message}'")
            
            # Pre-process: Detect shared intent và inject instruction
            is_shared_detected = detect_shared_intent(user_message)
            if is_shared_detected:
                print(f"[CoreEngine] ✅ Detected SHARED data intent")
                # Save to context for tools to access
                self.ctx.is_shared_current_message = True
                # Inject explicit instruction for agent
                user_message = user_message + "\n\n⚠️ QUAN TRỌNG: Đây là DATA CHUNG cho tất cả users. Hãy gọi tool với is_shared=True"
            else:
                self.ctx.is_shared_current_message = False
            
            # Run agent
            result = await self.agent_executor.ainvoke({"input": user_message})
            
            # Extract response
            response_text = result.get("output", "")
            intermediate_steps = result.get("intermediate_steps", [])
            
            # Determine tool used
            tool_used = None
            if intermediate_steps:
                last_step = intermediate_steps[-1]
                if len(last_step) > 0:
                    tool_used = last_step[0].tool if hasattr(last_step[0], 'tool') else None
            
            # Save to chat history
            self.ctx.chat_history.append({
                "role": "user",
                "content": user_message,
                "timestamp": datetime.now(VN_TZ).isoformat()
            })
            self.ctx.chat_history.append({
                "role": "assistant",
                "content": response_text,
                "timestamp": datetime.now(VN_TZ).isoformat()
            })
            
            return {
                "success": True,
                "type": "text",
                "content": response_text,
                "response": response_text,  # Alias for API compatibility
                "intermediate_steps": [str(step) for step in intermediate_steps],
                "tool_used": tool_used,
                "user_email": self.ctx.user_email,
                "timestamp": datetime.now(VN_TZ).isoformat()
            }
        
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            print(f"❌ [CoreEngine] Error: {e}\n{error_detail}")
            
            return {
                "success": False,
                "type": "text",
                "content": f"❌ Lỗi khi xử lý: {str(e)}",
                "response": f"❌ Lỗi khi xử lý: {str(e)}",
                "error": str(e),
                "error_detail": error_detail,
                "user_email": self.ctx.user_email,
                "timestamp": datetime.now(VN_TZ).isoformat()
            }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

async def process_message_for_user(
    user_email: str,
    message: str,
    user_name: str = "",
    is_admin: bool = False,
    mode: str = "AGENT",
    **kwargs
) -> dict:
    """
    Helper function để xử lý message cho user.
    
    Usage từ API:
        result = await process_message_for_user(
            user_email="user@example.com",
            message="tôi thích ăn gì?"
        )
    """
    context = UserContext(
        user_email=user_email,
        user_name=user_name,
        is_admin=is_admin,
        mode=mode,
        **kwargs
    )
    
    engine = CoreLogicEngine(context)
    return await engine.process_message(message)


# ============================================================================
# MAIN (FOR TESTING)
# ============================================================================

if __name__ == "__main__":
    async def test():
        """Test core logic"""
        print("🧪 Testing Core Logic Engine...")
        
        # Test 1: RAG query
        result = await process_message_for_user(
            user_email="test@example.com",
            message="tôi thích ăn gì?"
        )
        print("\n📊 RESULT 1:")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        
        # Test 2: Task list
        result2 = await process_message_for_user(
            user_email="test@example.com",
            message="xem danh sách công việc"
        )
        print("\n📊 RESULT 2:")
        print(json.dumps(result2, indent=2, ensure_ascii=False))
    
    # Run test
    asyncio.run(test())
