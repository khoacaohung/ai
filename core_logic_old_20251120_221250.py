# core_logic.py
# 🚀 CORE LOGIC ENGINE - Độc lập khỏi Chainlit
# Xử lý message với full agent logic (tools, RAG, LLM)
# Có thể gọi từ: Chainlit UI, API external, CLI, etc.

import os
import re
import json
import asyncio
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import pytz

# LangChain imports
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres.vectorstores import PGVector
from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.tools import tool
from pydantic import BaseModel, Field

# Local modules
from postgres_utils import get_postgres_connection_string
import task_manager as tm
import note_manager as nm
import file_manager as fm
import reminder_manager as rm
import ocrm_api as ocrm
from dotenv import load_dotenv

load_dotenv()

# ============================================================================
# GLOBAL CONFIGURATION
# ============================================================================

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")
_PGVECTOR_COLLECTION_NAME = "shared_vectorstore"

# Shared vectorstore instance (singleton)
_SHARED_VECTORSTORE = None
_EMBEDDINGS = None

# ============================================================================
# CORE ENGINE CLASS
# ============================================================================

class CoreLogicEngine:
    """
    Core Logic Engine - Xử lý message với full agent capabilities
    
    Có thể khởi tạo và sử dụng độc lập:
    - Từ Chainlit UI (có cl.user_session)
    - Từ API endpoint (không có Chainlit context)
    - Từ CLI/script
    
    Usage:
        engine = CoreLogicEngine(user_email="user@example.com")
        result = await engine.process_message("tôi thích ăn gì?")
    """
    
    def __init__(
        self,
        user_email: str,
        user_name: str = "",
        is_admin: bool = False,
        mode: str = "AGENT",
        session_id: Optional[str] = None,
        chat_history: Optional[List] = None
    ):
        """
        Khởi tạo engine với user context
        
        Args:
            user_email: Email của user (bắt buộc)
            user_name: Tên hiển thị
            is_admin: Quyền admin
            mode: "AGENT" hoặc "SELL"
            session_id: ID của session (tùy chọn)
            chat_history: Lịch sử chat (tùy chọn)
        """
        self.user_email = user_email.lower()
        self.user_name = user_name
        self.is_admin = is_admin
        self.mode = mode
        self.session_id = session_id or f"api_{self.user_email.replace('@', '_at_').replace('.', '_')}"
        self.chat_history = chat_history or []
        
        # LLMs
        self.llm_logic = ChatOpenAI(model="gpt-4o-mini", temperature=0, api_key=OPENAI_API_KEY)
        self.llm_vision = ChatOpenAI(model="gpt-4o-mini", temperature=0, api_key=OPENAI_API_KEY)
        
        # Vectorstore & Embeddings (shared)
        self._init_vectorstore()
        
        # Agent (will be initialized on first use)
        self.agent_executor = None
        
        print(f"✅ [CoreEngine] Initialized for user: {self.user_email} (mode: {self.mode})")
    
    def _init_vectorstore(self):
        """Khởi tạo shared vectorstore"""
        global _SHARED_VECTORSTORE, _EMBEDDINGS
        
        if _EMBEDDINGS is None:
            _EMBEDDINGS = OpenAIEmbeddings(
                model="text-embedding-3-small",
                api_key=OPENAI_API_KEY
            )
            print("✅ [CoreEngine] Embeddings initialized")
        
        if _SHARED_VECTORSTORE is None:
            connection_string = get_postgres_connection_string()
            _SHARED_VECTORSTORE = PGVector(
                connection=connection_string,
                embeddings=_EMBEDDINGS,
                collection_name=_PGVECTOR_COLLECTION_NAME,
                use_jsonb=True,
                pre_delete_collection=False,
            )
            print(f"✅ [CoreEngine] Shared VectorStore initialized (pgvector)")
        
        self.vectorstore = _SHARED_VECTORSTORE
        self.embeddings = _EMBEDDINGS
        self.retriever = self.vectorstore.as_retriever(search_kwargs={"k": 100})
    
    async def _build_agent(self) -> AgentExecutor:
        """
        Xây dựng agent với đầy đủ tools
        (Tương tự logic trong app.py setup_chat_session)
        """
        
        # ========================================================================
        # DEFINE TOOLS (Simplified - chỉ core tools, không có UI dependencies)
        # ========================================================================
        
        @tool
        async def hoi_thong_tin(cau_hoi: str):
            """
            📚 HỎI THÔNG TIN - Tìm kiếm trong bộ nhớ RAG
            """
            try:
                # Simple RAG query
                results = await asyncio.to_thread(
                    self.vectorstore.similarity_search,
                    cau_hoi,
                    k=5,
                    filter={"user_id": self.user_email}
                )
                
                if not results:
                    return f"ℹ️ Không tìm thấy thông tin về '{cau_hoi}'"
                
                # Combine results
                context = "\n\n".join([doc.page_content for doc in results])
                
                # Use LLM to answer - TRẢ RA ĐÚNG CONTEXT NGUYÊN BẢN
                answer_prompt = f"""
Bạn là trợ lý thông tin. Dựa trên context dưới đây, trả lời câu hỏi của user.

QUAN TRỌNG: 
- Trả lời CHÍNH XÁC theo context
- HIỂN THỊ ĐẦY ĐỦ thông tin (user, pass, IP, etc.)
- KHÔNG che giấu hoặc tóm tắt
- Format rõ ràng, dễ đọc

CONTEXT:
{context}

CÂU HỎI: {cau_hoi}

TRẢ LỜI (đầy đủ chi tiết):"""
                
                response = await self.llm_logic.ainvoke(answer_prompt)
                return response.content
                
            except Exception as e:
                return f"❌ Lỗi khi tìm kiếm: {e}"
        
        @tool
        async def luu_thong_tin(noi_dung: str, fact_key: str = "general", fact_label: str = "General"):
            """
            💾 LƯU THÔNG TIN vào bộ nhớ
            """
            try:
                timestamp = datetime.now(VN_TZ).isoformat()
                metadata = {
                    "user_id": self.user_email,
                    "file_type": "text",
                    "timestamp": timestamp,
                    "fact_key": fact_key,
                    "fact_label": fact_label,
                    "entry_type": "parent_doc"
                }
                
                await asyncio.to_thread(
                    self.vectorstore.add_texts,
                    texts=[noi_dung],
                    metadatas=[metadata]
                )
                
                return f"✅ Đã lưu thông tin vào bộ nhớ (danh mục: {fact_label})"
                
            except Exception as e:
                return f"❌ Lỗi khi lưu: {e}"
        
        @tool
        async def xem_danh_sach_cong_viec(filter_status: str = "uncompleted"):
            """
            📋 XEM DANH SÁCH CÔNG VIỆC
            """
            try:
                if filter_status == "uncompleted":
                    all_tasks = await asyncio.to_thread(
                        tm.get_tasks,
                        user_email=self.user_email,
                        status=None
                    )
                    tasks = [t for t in all_tasks if t.get("status") != "completed"]
                elif filter_status == "completed":
                    tasks = await asyncio.to_thread(
                        tm.get_tasks,
                        user_email=self.user_email,
                        status="completed"
                    )
                else:
                    tasks = await asyncio.to_thread(
                        tm.get_tasks,
                        user_email=self.user_email,
                        status=None
                    )
                
                if not tasks:
                    return f"📭 Không có công việc nào ({filter_status})"
                
                # Format as text
                result = f"📋 **Danh sách công việc ({filter_status})**: {len(tasks)} task(s)\n\n"
                for task in tasks[:10]:  # Limit to 10
                    due = task.get('due_date')
                    if due and hasattr(due, 'strftime'):
                        due_str = due.strftime('%d/%m/%Y %H:%M')
                    else:
                        due_str = str(due) if due else "N/A"
                    
                    result += f"#{task['id']} - {task['title']}\n"
                    result += f"   ⏰ {due_str} | 🎯 {task.get('priority', 'medium')}\n"
                    if task.get('description'):
                        result += f"   📝 {task['description'][:50]}...\n"
                    result += "\n"
                
                return result
                
            except Exception as e:
                return f"❌ Lỗi: {e}"
        
        @tool
        async def tao_cong_viec(
            title: str,
            due_date: str,
            description: str = "",
            priority: str = "medium"
        ):
            """
            ➕ TẠO CÔNG VIỆC MỚI
            """
            try:
                # Parse due date (simplified)
                from dateutil import parser as dtparser
                try:
                    due_datetime = dtparser.parse(due_date, fuzzy=True)
                except:
                    # Fallback: tomorrow 9am
                    due_datetime = datetime.now(VN_TZ) + timedelta(days=1)
                    due_datetime = due_datetime.replace(hour=9, minute=0, second=0)
                
                task_id = await asyncio.to_thread(
                    tm.create_task,
                    user_email=self.user_email,
                    title=title,
                    description=description or None,
                    due_date=due_datetime,
                    priority=priority.lower(),
                    tags=[],
                    assigned_to=None,
                    assigned_by=self.user_email
                )
                
                return f"✅ Đã tạo công việc #{task_id}: {title} (Hạn: {due_datetime.strftime('%d/%m/%Y %H:%M')})"
                
            except Exception as e:
                return f"❌ Lỗi: {e}"
        
        @tool
        async def danh_dau_hoan_thanh(task_id: int):
            """
            ✅ ĐÁNH DẤU CÔNG VIỆC HOÀN THÀNH
            """
            try:
                success = await asyncio.to_thread(
                    tm.complete_task,
                    task_id=task_id,
                    user_email=self.user_email
                )
                
                if success:
                    return f"✅ Đã hoàn thành công việc #{task_id}"
                else:
                    return f"❌ Không tìm thấy task #{task_id}"
                    
            except Exception as e:
                return f"❌ Lỗi: {e}"
        
        @tool
        async def tim_kiem_san_pham(keywords: str, get_all: bool = False):
            """
            🔍 TÌM KIẾM SẢN PHẨM từ OCRM
            """
            try:
                products = await ocrm.search_products(
                    keywords=keywords,
                    user_id=self.user_email,
                    get_all_pages=get_all
                )
                
                if not products:
                    return f"ℹ️ Không tìm thấy sản phẩm với từ khóa '{keywords}'"
                
                # Format results
                result = f"🔍 Tìm thấy {len(products)} sản phẩm:\n\n"
                for p in products[:5]:  # Limit to 5
                    result += f"• {p.get('name', 'N/A')} (ID: {p.get('product_id', 'N/A')})\n"
                    result += f"  Giá: {p.get('price', 'N/A')} | Tồn: {p.get('stock', 'N/A')}\n\n"
                
                return result
                
            except Exception as e:
                return f"❌ Lỗi: {e}"
        
        # ========================================================================
        # BUILD AGENT
        # ========================================================================
        
        tools = [
            hoi_thong_tin,
            luu_thong_tin,
            xem_danh_sach_cong_viec,
            tao_cong_viec,
            danh_dau_hoan_thanh,
            tim_kiem_san_pham
        ]
        
        system_prompt = """
Bạn là trợ lý AI thông minh, giúp người dùng quản lý công việc, tìm kiếm thông tin, và tra cứu sản phẩm.

**NGUYÊN TẮC:**
1. LUÔN gọi tool phù hợp - KHÔNG trả lời trực tiếp
2. Phân tích ý định user cẩn thận
3. Gọi tool với đầy đủ tham số

**CÁC TOOL KHÁN DỤNG:**
- hoi_thong_tin: Tìm kiếm trong bộ nhớ
- luu_thong_tin: Lưu thông tin mới
- xem_danh_sach_cong_viec: Xem tasks
- tao_cong_viec: Tạo task mới
- danh_dau_hoan_thanh: Hoàn thành task
- tim_kiem_san_pham: Tìm sản phẩm OCRM

QUAN TRỌNG: Chỉ gọi tool, KHÔNG trả lời trực tiếp!
"""
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])
        
        agent = create_openai_tools_agent(
            llm=self.llm_logic,
            tools=tools,
            prompt=prompt,
        )
        
        agent_executor = AgentExecutor(
            agent=agent,
            tools=tools,
            verbose=True,
            handle_parsing_errors=True,
            return_intermediate_steps=True,
            max_iterations=3
        )
        
        print(f"✅ [CoreEngine] Agent built with {len(tools)} tools")
        return agent_executor
    
    async def process_message(self, user_message: str) -> Dict[str, Any]:
        """
        Xử lý message với full agent logic
        
        Args:
            user_message: Tin nhắn từ user
        
        Returns:
            {
                "response": "Câu trả lời",
                "intermediate_steps": [...],
                "tool_used": "tool_name",
                "success": True/False
            }
        """
        try:
            # Build agent nếu chưa có
            if self.agent_executor is None:
                self.agent_executor = await self._build_agent()
            
            print(f"[CoreEngine] Processing message: '{user_message}'")
            
            # Run agent
            result = await self.agent_executor.ainvoke({
                "input": user_message
            })
            
            # Extract response
            response_text = result.get("output", "")
            intermediate_steps = result.get("intermediate_steps", [])
            
            # Determine which tool was used
            tool_used = None
            if intermediate_steps:
                last_step = intermediate_steps[-1]
                if len(last_step) > 0:
                    tool_used = last_step[0].tool if hasattr(last_step[0], 'tool') else None
            
            # Save to chat history
            self.chat_history.append({
                "role": "user",
                "content": user_message,
                "timestamp": datetime.now(VN_TZ).isoformat()
            })
            self.chat_history.append({
                "role": "assistant",
                "content": response_text,
                "timestamp": datetime.now(VN_TZ).isoformat()
            })
            
            return {
                "success": True,
                "response": response_text,
                "intermediate_steps": [str(step) for step in intermediate_steps],
                "tool_used": tool_used,
                "user_email": self.user_email,
                "timestamp": datetime.now(VN_TZ).isoformat()
            }
            
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            print(f"❌ [CoreEngine] Error: {e}\n{error_detail}")
            
            return {
                "success": False,
                "response": f"❌ Lỗi khi xử lý: {str(e)}",
                "error": str(e),
                "error_detail": error_detail,
                "user_email": self.user_email,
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
    mode: str = "AGENT"
) -> Dict[str, Any]:
    """
    Helper function để xử lý message cho user
    (Wrapper cho CoreLogicEngine)
    
    Usage từ API:
        result = await process_message_for_user(
            user_email="user@example.com",
            message="tôi thích ăn gì?"
        )
    """
    engine = CoreLogicEngine(
        user_email=user_email,
        user_name=user_name,
        is_admin=is_admin,
        mode=mode
    )
    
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
        print("\n📊 RESULT:")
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
