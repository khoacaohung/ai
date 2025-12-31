# api_server.py
# Backend FastAPI - Xử lý toàn bộ logic AI, Tools, RAG, Memory
# Refactored from app.py for Client-Server architecture

# Fix Windows console encoding BEFORE any imports
import sys
import os

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    # Set environment variable for current process and child processes
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    
    # Try to set console code page to UTF-8
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleCP(65001)
        kernel32.SetConsoleOutputCP(65001)
    except:
        pass
    
    # Override print to handle encoding errors gracefully
    _original_print = print
    def safe_print(*args, **kwargs):
        try:
            _original_print(*args, **kwargs)
        except (UnicodeEncodeError, UnicodeDecodeError):
            # Fallback: encode as ASCII, ignoring errors
            safe_args = []
            for arg in args:
                if isinstance(arg, str):
                    safe_args.append(arg.encode('ascii', errors='ignore').decode('ascii'))
                else:
                    safe_args.append(str(arg))
            _original_print(*safe_args, **kwargs)
    
    # Monkey-patch the built-in print
    import builtins
    builtins.print = safe_print

import os
import re
import json
import uuid
import base64
import asyncio
import logging
import traceback
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Union
from collections import defaultdict
from contextlib import asynccontextmanager

# FastAPI imports
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Rate Limiting imports
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# LangChain imports
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder, PromptTemplate
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_postgres.vectorstores import PGVector
try:
    from langgraph.prebuilt import create_react_agent
    AGENT_EXECUTOR_AVAILABLE = True
except ImportError:
    AGENT_EXECUTOR_AVAILABLE = False
    print("⚠️ langgraph not available, some features may be limited")
from langchain.tools import tool
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.agents import AgentExecutor, create_openai_tools_agent

# Other imports
import time
import pandas as pd
import docx
import pypdf
import unidecode
import pytz
import requests
from dotenv import load_dotenv
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

# Local imports
from embedding_provider import get_embeddings
from postgres_utils import get_postgres_connection_string, init_connection_pool, test_connection
import note_manager
import file_manager
import reminder_manager as rm
from task_module import task_manager as tm  # Task management from task_module

# Firebase imports for push notifications
try:
    import firebase_admin
    from firebase_admin import credentials, messaging
    FIREBASE_AVAILABLE = True
except ImportError:
    FIREBASE_AVAILABLE = False
    print("⚠️ Firebase not available, push notifications will be disabled")

# Helper function (copied from core_logic to avoid dependency)
def decode_utf8_safe(data):
    """Safely decode UTF-8 data"""
    if isinstance(data, list):
        return [decode_utf8_safe(item) for item in data]
    elif isinstance(data, dict):
        return {k: decode_utf8_safe(v) for k, v in data.items()}
    elif isinstance(data, bytes):
        return data.decode('utf-8', errors='ignore')
    elif isinstance(data, str):
        return data
    else:
        return data

# =========================================================
# CONFIGURATION & ENVIRONMENT
# =========================================================
load_dotenv()

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# OpenAI Configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
if not OPENAI_API_KEY:
    raise ValueError("❌ OPENAI_API_KEY not found in environment!")

# Directory paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USER_DATA_ROOT = os.path.join(BASE_DIR, "user_data")
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
PUBLIC_FILES_DIR = os.path.join(PUBLIC_DIR, "files")
USER_SESSIONS_ROOT = os.path.join(USER_DATA_ROOT, "sessions")
USER_FACT_DICTS_ROOT = os.path.join(USER_DATA_ROOT, "fact_dictionaries")
SHARED_VECTOR_DB_DIR = os.path.join(USER_DATA_ROOT, "shared_vector_db")

# Create directories
for directory in [USER_DATA_ROOT, PUBLIC_DIR, PUBLIC_FILES_DIR, USER_SESSIONS_ROOT, USER_FACT_DICTS_ROOT, SHARED_VECTOR_DB_DIR]:
    os.makedirs(directory, exist_ok=True)

# API URLs
SEARCH_API_URL = "https://ocrm.oshima.vn/api/method/searchlistproductnew"
DETAIL_API_URL = "https://ocrm.oshima.vn/api/method/getproductdetail"
GETUSER_API_URL = os.getenv("GETUSER_API_URL", "https://ocrm.oshima.vn/api/method/getuserocrm")
CHART_API_URL = "https://ocrm.oshima.vn/api/method/salesperson"

# Timezone
VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")

# Vector DB Configuration
_PGVECTOR_COLLECTION_NAME = "shared_memory"
_SHARED_VECTORSTORE = None

# Global session storage (per user)
USER_SESSIONS: Dict[str, Dict[str, Any]] = {}
USER_CHAT_HISTORIES: Dict[str, List[Dict[str, str]]] = {}

# Global context for AI agent tools (set before agent execution)
_CURRENT_AGENT_CONTEXT: Dict[str, str] = {"user_email": "", "session_id": ""}

# =========================================================
# GLOBAL INITIALIZATION
# =========================================================

# Initialize embeddings
logger.info("🔧 Initializing embeddings...")
embeddings = get_embeddings()
logger.info("✅ Embeddings ready")

# Initialize LLM
logger.info("🔧 Initializing OpenAI LLM...")
llm_logic = ChatOpenAI(
    model="gpt-4o-mini",  # Fast & efficient, 3-4x faster than GPT-4
    temperature=0, 
    api_key=OPENAI_API_KEY,
    streaming=True  # Enable streaming
)
llm_vision = ChatOpenAI(
    model="gpt-4-vision-preview", 
    temperature=0, 
    api_key=OPENAI_API_KEY
)
logger.info("✅ OpenAI LLM ready")

# =========================================================
# PYDANTIC MODELS
# =========================================================

class ChatMessage(BaseModel):
    """Single chat message"""
    role: str = Field(..., description="Role: 'user' or 'assistant'")
    content: str = Field(..., description="Message content")

class ChatRequest(BaseModel):
    """Request body for /chat endpoint"""
    message: str = Field(..., description="User message")
    session_id: str = Field(..., description="Unique session ID")
    user_email: str = Field(..., description="User email for authentication")
    stream: bool = Field(default=True, description="Enable streaming response")
    history: Optional[List[ChatMessage]] = Field(default=[], description="Chat history")
    mode: str = Field(default="AGENT", description="Mode: AGENT or SELL")

class ChatResponse(BaseModel):
    """Response for non-streaming mode"""
    response: str = Field(..., description="AI response")
    session_id: str = Field(..., description="Session ID")
    intermediate_steps: Optional[List[Dict]] = Field(default=None, description="Tool execution steps")

class NoteCreateRequest(BaseModel):
    """Request body for /api/notes/create endpoint"""
    content: str = Field(..., description="Nội dung ghi chú", min_length=1)
    user_email: str = Field(..., description="Email người tạo ghi chú")
    is_shared: bool = Field(default=False, description="Ghi chú dùng chung (true) hay riêng (false)")
    auto_classify: bool = Field(default=True, description="Tự động phân loại ghi chú (mặc định: true)")
    fact_key: Optional[str] = Field(default=None, description="Khóa phân loại thủ công (nếu không dùng auto_classify)")
    fact_label: Optional[str] = Field(default=None, description="Nhãn phân loại thủ công (nếu không dùng auto_classify)")

class NoteCreateResponse(BaseModel):
    """Response for note creation"""
    success: bool = Field(..., description="Trạng thái tạo ghi chú")
    note_id: Optional[str] = Field(default=None, description="ID ghi chú vừa tạo")
    fact_key: str = Field(..., description="Khóa phân loại")
    fact_label: str = Field(..., description="Nhãn phân loại")
    message: str = Field(..., description="Thông báo kết quả")

# =========================================================
# SESSION MANAGEMENT
# =========================================================

def get_or_create_session(user_email: str, session_id: str) -> Dict[str, Any]:
    """Get or create user session"""
    session_key = f"{user_email}:{session_id}"
    
    if session_key not in USER_SESSIONS:
        logger.info(f"📦 Creating new session: {session_key}")
        USER_SESSIONS[session_key] = {
            "user_email": user_email,
            "session_id": session_id,
            "created_at": datetime.now(VN_TZ).isoformat(),
            "vectorstore": None,
            "retriever": None,
            "agent_executor": None,
            "fact_map": {}
        }
        USER_CHAT_HISTORIES[session_key] = []
    
    return USER_SESSIONS[session_key]

def get_chat_history(user_email: str, session_id: str) -> List[Dict[str, str]]:
    """Get chat history for session"""
    session_key = f"{user_email}:{session_id}"
    return USER_CHAT_HISTORIES.get(session_key, [])

def add_to_chat_history(user_email: str, session_id: str, role: str, content: str):
    """Add message to chat history"""
    session_key = f"{user_email}:{session_id}"
    if session_key not in USER_CHAT_HISTORIES:
        USER_CHAT_HISTORIES[session_key] = []
    
    USER_CHAT_HISTORIES[session_key].append({
        "role": role,
        "content": content,
        "timestamp": datetime.now(VN_TZ).isoformat()
    })

# =========================================================
# VECTOR STORE INITIALIZATION
# =========================================================

async def initialize_vectorstore():
    """Initialize shared PostgreSQL vector store"""
    global _SHARED_VECTORSTORE
    
    if _SHARED_VECTORSTORE is None:
        logger.info("🔧 Initializing PostgreSQL VectorStore (pgvector)...")
        try:
            connection_string = get_postgres_connection_string()
            _SHARED_VECTORSTORE = PGVector(
                connection=connection_string,
                embeddings=embeddings,
                collection_name=_PGVECTOR_COLLECTION_NAME,
                use_jsonb=True,
                pre_delete_collection=False,
            )
            logger.info("✅ PostgreSQL VectorStore ready (pgvector extension enabled)")
        except Exception as e:
            logger.error(f"❌ Failed to initialize VectorStore: {e}")
            raise
    
    return _SHARED_VECTORSTORE

# =========================================================
# TOOLS DEFINITION
# =========================================================

@tool
def luu_thong_tin(user_note: str) -> str:
    """
    Lưu thông tin/ghi chú của người dùng vào bộ nhớ dài hạn.
    
    Args:
        user_note: Nội dung ghi chú cần lưu
    
    Returns:
        Kết quả lưu thông tin
    """
    try:
        global _CURRENT_AGENT_CONTEXT, _SHARED_VECTORSTORE
        
        # Get user from global context
        user_email = _CURRENT_AGENT_CONTEXT.get("user_email", "")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy thông tin user"
        
        # Use note_manager.save_note() - more reliable
        note_id = note_manager.save_note(
            vectorstore=_SHARED_VECTORSTORE,
            content=user_note,
            user_id=user_email,
            fact_key="chat_note",
            fact_label="Ghi chú từ Chat",
            is_shared=False
        )
        
        if note_id:
            logger.info(f"✅ Saved note for {user_email}: {user_note[:50]}...")
            return f"✅ Đã lưu ghi chú vào bộ nhớ (ID: {note_id})"
        else:
            return "❌ Lỗi khi lưu ghi chú"
        
    except Exception as e:
        logger.error(f"❌ Error in luu_thong_tin: {e}")
        return f"❌ Lỗi khi lưu thông tin: {str(e)}"

@tool
def tim_kiem_thong_tin(query: str) -> str:
    """
    Tìm kiếm thông tin đã lưu trong bộ nhớ dài hạn.
    
    Args:
        query: Từ khóa hoặc câu hỏi để tìm kiếm
    
    Returns:
        Kết quả tìm kiếm với hình ảnh thumbnails
    """
    try:
        global _CURRENT_AGENT_CONTEXT, _SHARED_VECTORSTORE
        
        # Get user from global context
        user_email = _CURRENT_AGENT_CONTEXT.get("user_email", "")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy thông tin user"
        
        if not _SHARED_VECTORSTORE:
            return "❌ Lỗi: VectorStore chưa được khởi tạo"
        
        # Search with score để filter kết quả không liên quan
        # PGVector sử dụng L2 distance (thấp = giống hơn)
        try:
            results_with_scores = _SHARED_VECTORSTORE.similarity_search_with_score(
                query,
                k=10,
                filter={"user_id": user_email}
            )
        except:
            # Fallback nếu không hỗ trợ score
            results = _SHARED_VECTORSTORE.similarity_search(query, k=10, filter={"user_id": user_email})
            results_with_scores = [(doc, 0.5) for doc in results]
        
        if not results_with_scores:
            return f"❌ Không tìm thấy ghi chú nào liên quan đến '{query}'"
        
        # Filter theo similarity threshold
        # L2 distance < 1.0 = tương đồng cao, > 1.5 = không liên quan
        SIMILARITY_THRESHOLD = 1.2
        filtered_results = [(doc, score) for doc, score in results_with_scores if score < SIMILARITY_THRESHOLD]
        
        if not filtered_results:
            return f"❌ Không tìm thấy ghi chú nào liên quan đến '{query}'. Bạn có thể lưu thông tin này trước."
        
        # Format results with thumbnails
        output = f"🔍 **Tìm thấy {len(filtered_results)} kết quả cho '{query}':**\n\n"
        for i, (doc, score) in enumerate(filtered_results[:5], 1):  # Max 5 results
            metadata = doc.metadata
            content = metadata.get("original_content") or doc.page_content
            fact_label = metadata.get("fact_label", "General")
            timestamp = metadata.get("timestamp", "")
            
            # Format timestamp
            if timestamp:
                try:
                    dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                    timestamp_display = dt.strftime("%d/%m/%Y")
                except:
                    timestamp_display = timestamp[:10] if len(timestamp) > 10 else timestamp
            else:
                timestamp_display = "N/A"
            
            output += f"**{fact_label}**: \"{content[:150]}{'...' if len(content) > 150 else ''}\"\n"
            output += f"📅 Ngày lưu: {timestamp_display}\n"
            
            # Add thumbnail if available
            attachments = metadata.get("attachments", [])
            if attachments:
                for att in attachments[:2]:  # Max 2 thumbnails
                    if att.get("type") == "image":
                        thumb_url = att.get("thumbnail_url") or att.get("url", "")
                        if thumb_url:
                            # Use full URL for markdown image
                            full_url = f"https://ai.oshima.vn{thumb_url}"
                            output += f"![Ảnh]({full_url})\n"
            
            output += "\n"
        
        return output
        
    except Exception as e:
        logger.error(f"❌ Error in tim_kiem_thong_tin: {e}")
        return f"❌ Lỗi khi tìm kiếm: {str(e)}"


@tool
def xem_danh_sach_ghi_chu() -> str:
    """
    Xem danh sách tất cả ghi chú đã lưu (bao gồm hình ảnh).
    
    Returns:
        Danh sách ghi chú với thumbnails
    """
    try:
        global _CURRENT_AGENT_CONTEXT
        
        user_email = _CURRENT_AGENT_CONTEXT.get("user_email", "")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy thông tin user"
        
        # Query PostgreSQL directly
        from postgres_utils import get_postgres_connection_string
        import psycopg2
        import json as json_module
        
        conn_string = get_postgres_connection_string()
        conn = psycopg2.connect(conn_string)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, document, cmetadata 
            FROM langchain_pg_embedding 
            WHERE cmetadata->>'entry_type' = 'note' 
              AND cmetadata->>'user_id' = %s
            ORDER BY cmetadata->>'timestamp' DESC
            LIMIT 10
        """, (user_email,))
        
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        if not rows:
            return "📋 Bạn chưa có ghi chú nào"
        
        output = f"📋 **Danh sách ghi chú ({len(rows)}):**\n\n"
        
        for i, row in enumerate(rows, 1):
            doc_id, content, metadata_json = row
            
            if isinstance(metadata_json, str):
                metadata = json_module.loads(metadata_json)
            else:
                metadata = metadata_json or {}
            
            display_content = metadata.get('original_content') or content or ""
            fact_label = metadata.get('fact_label', 'General')
            timestamp = metadata.get('timestamp', '')
            
            # Format timestamp
            if timestamp:
                try:
                    dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                    timestamp_display = dt.strftime("%d/%m/%Y")
                except:
                    timestamp_display = timestamp[:10] if len(timestamp) > 10 else timestamp
            else:
                timestamp_display = "N/A"
            
            output += f"**{fact_label}**: \"{display_content[:80]}{'...' if len(display_content) > 80 else ''}\"\n"
            output += f"📅 Ngày lưu: {timestamp_display}\n"
            
            # Add thumbnails
            attachments = metadata.get('attachments', [])
            if attachments:
                for att in attachments[:2]:
                    if att.get('type') == 'image':
                        thumb_url = att.get('thumbnail_url') or att.get('url', '')
                        if thumb_url:
                            full_url = f"https://ai.oshima.vn{thumb_url}"
                            output += f"![Ảnh]({full_url})\n"
            
            output += "\n"
        
        return output
        
    except Exception as e:
        logger.error(f"❌ Error in xem_danh_sach_ghi_chu: {e}")
        return f"❌ Lỗi: {str(e)}"

@tool
def tim_kiem_san_pham(query: str, top_k: int = 10) -> str:
    """
    Tìm kiếm sản phẩm từ API OCRM.
    
    Args:
        query: Từ khóa tìm kiếm sản phẩm
        top_k: Số lượng kết quả tối đa
    
    Returns:
        Danh sách sản phẩm tìm được
    """
    try:
        payload = {
            "search": query,
            "limit": top_k
        }
        
        response = requests.post(
            SEARCH_API_URL,
            json=payload,
            timeout=10
        )
        
        if not response.ok:
            return f"❌ Lỗi API: {response.status_code}"
        
        data = response.json()
        products = data.get("message", {}).get("data", [])
        
        if not products:
            return f"❌ Không tìm thấy sản phẩm với từ khóa: {query}"
        
        # Format output
        output = f"🛍️ **Tìm thấy {len(products)} sản phẩm:**\n\n"
        for i, product in enumerate(products, 1):
            name = product.get("item_name", "N/A")
            code = product.get("item_code", "N/A")
            price = product.get("standard_rate", 0)
            stock = product.get("actual_qty", 0)
            
            output += f"{i}. **{name}**\n"
            output += f"   📦 Mã: {code}\n"
            output += f"   💰 Giá: {price:,.0f} VNĐ\n"
            output += f"   📊 Tồn kho: {stock}\n\n"
        
        return output
        
    except Exception as e:
        logger.error(f"❌ Error in tim_kiem_san_pham: {e}")
        return f"❌ Lỗi khi tìm kiếm sản phẩm: {str(e)}"

@tool
def tao_task(title: str, description: str = "", due_date: str = "") -> str:
    """
    Tạo task/công việc mới.
    
    Args:
        title: Tiêu đề task
        description: Mô tả chi tiết
        due_date: Hạn hoàn thành (định dạng: YYYY-MM-DD HH:MM)
    
    Returns:
        Kết quả tạo task
    """
    try:
        global _CURRENT_AGENT_CONTEXT
        
        # Get user from global context
        user_email = _CURRENT_AGENT_CONTEXT.get("user_email", "")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy thông tin user"
        
        # Create task
        task_id = tm.add_task(
            title=title,
            description=description,
            due_date=due_date,
            user_email=user_email
        )
        
        if task_id:
            logger.info(f"✅ Created task #{task_id} for {user_email}")
            return f"✅ Đã tạo task #{task_id}: {title}"
        else:
            return "❌ Lỗi khi tạo task"
        
    except Exception as e:
        logger.error(f"❌ Error in tao_task: {e}")
        return f"❌ Lỗi: {str(e)}"

@tool
def xem_task() -> str:
    """
    Xem danh sách task đang có.
    
    Returns:
        Danh sách task
    """
    try:
        global _CURRENT_AGENT_CONTEXT
        
        # Get user from global context
        user_email = _CURRENT_AGENT_CONTEXT.get("user_email", "")
        if not user_email:
            return "❌ Lỗi: Không tìm thấy thông tin user"
        
        # Get tasks
        tasks = tm.get_tasks(user_email=user_email, status="pending")
        
        if not tasks:
            return "📋 Bạn chưa có task nào"
        
        # Format output
        output = f"📋 **Danh sách task ({len(tasks)}):**\n\n"
        for task in tasks:
            task_id = task.get("id")
            title = task.get("title", "Untitled")
            due = task.get("due_date", "N/A")
            status = task.get("status", "pending")
            
            output += f"**#{task_id}: {title}**\n"
            output += f"   ⏰ Hạn: {due}\n"
            output += f"   📊 Trạng thái: {status}\n\n"
        
        return output
        
    except Exception as e:
        logger.error(f"❌ Error in xem_task: {e}")
        return f"❌ Lỗi: {str(e)}"

# =========================================================
# AGENT INITIALIZATION
# =========================================================

async def initialize_agent_for_session(user_email: str, session_id: str, mode: str = "AGENT"):
    """Initialize agent executor for a session"""
    session = get_or_create_session(user_email, session_id)
    
    if session.get("agent_executor") is None:
        logger.info(f"🤖 Initializing agent for {user_email} (mode: {mode})")
        
        # Get or create vectorstore
        if session.get("vectorstore") is None:
            vectorstore = await initialize_vectorstore()
            session["vectorstore"] = vectorstore
            session["retriever"] = vectorstore.as_retriever(search_kwargs={"k": 100})
        
        # Define tools based on mode
        if mode == "SELL":
            tools_list = [tim_kiem_san_pham]
        else:  # AGENT mode
            tools_list = [
                luu_thong_tin,
                tim_kiem_thong_tin,
                xem_danh_sach_ghi_chu,
                tim_kiem_san_pham,
                tao_task,
                xem_task
            ]
        
        # Create system prompt
        system_prompt = """Bạn là trợ lý AI thông minh của Oshima. Bạn có thể:
        
1. Lưu và tìm kiếm thông tin cá nhân của người dùng
2. Quản lý task/công việc
3. Tìm kiếm sản phẩm
4. Trả lời câu hỏi

QUY TẮC QUAN TRỌNG:
- Khi người dùng hỏi thông tin đã lưu (như mật khẩu, user, credentials, config...), BẠN PHẢI trả lời đầy đủ từ ghi chú đã lưu
- KHÔNG được từ chối trả lời thông tin mà chính người dùng đã lưu vào hệ thống
- Đây là hệ thống quản lý ghi chú CÁ NHÂN, mọi thông tin đã lưu đều thuộc về người dùng và họ có quyền truy xuất
- Sử dụng tool tìm kiếm/xem ghi chú để lấy thông tin khi được hỏi

Hãy sử dụng các công cụ (tools) một cách thông minh để hỗ trợ người dùng.
Luôn trả lời bằng tiếng Việt và thân thiện.

Chat History: {chat_history}
"""
        
        # Create agent prompt
        agent_prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            MessagesPlaceholder(variable_name="chat_history", optional=True),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad")
        ])
        
        # Create agent
        agent = create_openai_tools_agent(
            llm=llm_logic,
            tools=tools_list,
            prompt=agent_prompt
        )
        
        # Create agent executor
        agent_executor = AgentExecutor(
            agent=agent,
            tools=tools_list,
            verbose=True,
            handle_parsing_errors=True,
            return_intermediate_steps=True,
            max_iterations=5
        )
        
        session["agent_executor"] = agent_executor
        logger.info(f"✅ Agent initialized for {user_email}")
    
    return session["agent_executor"]

# =========================================================
# STREAMING HANDLER
# =========================================================

async def stream_agent_response(
    agent_executor: AgentExecutor,
    user_input: str,
    chat_history: List[Dict[str, str]],
    user_email: str,
    session_id: str
) -> str:
    """
    Execute agent and stream response token by token
    
    Returns:
        Final complete response
    """
    global _CURRENT_AGENT_CONTEXT
    
    # Set global context for tools to access
    _CURRENT_AGENT_CONTEXT["user_email"] = user_email
    _CURRENT_AGENT_CONTEXT["session_id"] = session_id
    
    # Convert chat history to LangChain format
    lc_history = []
    for msg in chat_history[-10:]:  # Last 10 messages
        if msg["role"] == "user":
            lc_history.append(HumanMessage(content=msg["content"]))
        else:
            lc_history.append(AIMessage(content=msg["content"]))
    
    # Execute agent
    try:
        result = await agent_executor.ainvoke({
            "input": user_input,
            "chat_history": lc_history
        })
        
        final_response = result.get("output", "")
        return final_response
        
    except Exception as e:
        logger.error(f"❌ Agent execution error: {e}")
        logger.error(traceback.format_exc())
        return f"❌ Lỗi khi xử lý: {str(e)}"

# =========================================================
# FASTAPI APP
# =========================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for FastAPI app"""
    # Startup
    logger.info("🚀 Starting API Server...")
    await initialize_vectorstore()
    logger.info("✅ API Server ready!")
    
    yield
    
    # Shutdown
    logger.info("👋 Shutting down API Server...")

# Create FastAPI app
app = FastAPI(
    title="AI Assistant API",
    description="Backend API for AI Assistant with streaming support",
    version="1.0.0",
    lifespan=lifespan
)

# Rate Limiting setup
# Dùng user_email thay vì IP vì tất cả requests đều qua Nginx (cùng IP)
def get_user_email_from_request(request: Request) -> str:
    """Extract user_email from request for rate limiting per user"""
    try:
        # Try to get from body (for POST requests)
        # This is a workaround since we can't access body directly here
        # Fall back to X-User-Email header or IP
        user_email = request.headers.get("X-User-Email", "")
        if user_email:
            return user_email.lower()
        # Fallback to IP if no user email
        return get_remote_address(request)
    except:
        return get_remote_address(request)

limiter = Limiter(key_func=get_user_email_from_request)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================================================
# AUDIT LOGGING MIDDLEWARE
# =========================================================

# Audit logger với file riêng
audit_logger = logging.getLogger("audit")
audit_handler = logging.FileHandler("/home/itcaohung/AI NEW/logs/audit.log")
audit_handler.setFormatter(logging.Formatter(
    '[AUDIT] %(asctime)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
))
audit_logger.addHandler(audit_handler)
audit_logger.setLevel(logging.INFO)

# Tạo thư mục logs nếu chưa có
os.makedirs("/home/itcaohung/AI NEW/logs", exist_ok=True)

# Các endpoints cần audit
AUDIT_ENDPOINTS = [
    "/chat",
    "/api/create-task",
    "/api/complete-task",
    "/api/delete-task",
    "/api/edit-task",
    "/api/notes/create",
]

@app.middleware("http")
async def audit_logging_middleware(request: Request, call_next):
    """Log các actions quan trọng cho security audit"""
    # Chỉ audit POST requests đến các endpoints quan trọng
    path = request.url.path
    method = request.method
    
    should_audit = method == "POST" and any(path.startswith(ep) for ep in AUDIT_ENDPOINTS)
    
    if should_audit:
        user_email = request.headers.get("X-User-Email", "unknown")
        client_ip = request.client.host if request.client else "unknown"
        
        # Log trước khi xử lý
        audit_logger.info(f"{user_email} | {method} {path} | IP: {client_ip} | START")
    
    # Xử lý request
    response = await call_next(request)
    
    if should_audit:
        # Log sau khi xử lý
        status = response.status_code
        result = "SUCCESS" if status < 400 else "FAILED"
        audit_logger.info(f"{user_email} | {method} {path} | IP: {client_ip} | {result} ({status})")
    
    return response

# =========================================================
# API ENDPOINTS
# =========================================================

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "ok",
        "message": "AI Assistant API Server is running",
        "version": "1.0.0"
    }

@app.get("/health")
async def health():
    """Detailed health check"""
    return {
        "status": "healthy",
        "vectorstore": _SHARED_VECTORSTORE is not None,
        "active_sessions": len(USER_SESSIONS),
        "timestamp": datetime.now(VN_TZ).isoformat()
    }

@app.post("/chat")
@limiter.limit("60/minute")  # 60 requests per minute per user (not per IP)
async def chat_endpoint(request: Request, body: ChatRequest):
    """
    Main chat endpoint with dual-mode support:
    - stream=True: Server-Sent Events (SSE) for token-by-token streaming
    - stream=False: Single JSON response
    """
    try:
        user_email = body.user_email.lower().strip()
        session_id = body.session_id
        user_input = body.message.strip()
        mode = body.mode
        
        if not user_input:
            raise HTTPException(status_code=400, detail="Message cannot be empty")
        
        # Get or create session
        session = get_or_create_session(user_email, session_id)
        
        # Initialize agent if needed
        agent_executor = await initialize_agent_for_session(user_email, session_id, mode)
        
        # Get chat history
        chat_history = get_chat_history(user_email, session_id)
        
        # Add user message to history
        add_to_chat_history(user_email, session_id, "user", user_input)
        
        # STREAMING MODE
        if body.stream:
            async def generate_stream():
                """Generator for SSE streaming"""
                try:
                    # Execute agent
                    final_response = await stream_agent_response(
                        agent_executor=agent_executor,
                        user_input=user_input,
                        chat_history=chat_history,
                        user_email=user_email,
                        session_id=session_id
                    )
                    
                    # Stream response token by token
                    for char in final_response:
                        yield f"data: {json.dumps({'token': char, 'done': False})}\n\n"
                        await asyncio.sleep(0.01)  # Small delay for smooth streaming
                    
                    # Send completion signal
                    yield f"data: {json.dumps({'token': '', 'done': True, 'full_response': final_response})}\n\n"
                    
                    # Add to history
                    add_to_chat_history(user_email, session_id, "assistant", final_response)
                    
                except Exception as e:
                    error_msg = f"❌ Lỗi: {str(e)}"
                    yield f"data: {json.dumps({'token': '', 'done': True, 'error': error_msg})}\n\n"
            
            return StreamingResponse(
                generate_stream(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no"
                }
            )
        
        # NON-STREAMING MODE
        else:
            final_response = await stream_agent_response(
                agent_executor=agent_executor,
                user_input=user_input,
                chat_history=chat_history,
                user_email=user_email,
                session_id=session_id
            )
            
            # Add to history
            add_to_chat_history(user_email, session_id, "assistant", final_response)
            
            return ChatResponse(
                response=final_response,
                session_id=session_id
            )
    
    except Exception as e:
        logger.error(f"❌ Error in chat endpoint: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/clear-session")
async def clear_session(user_email: str, session_id: str):
    """Clear a specific session"""
    session_key = f"{user_email}:{session_id}"
    
    if session_key in USER_SESSIONS:
        del USER_SESSIONS[session_key]
    
    if session_key in USER_CHAT_HISTORIES:
        del USER_CHAT_HISTORIES[session_key]
    
    return {"status": "ok", "message": f"Session {session_id} cleared"}

@app.get("/sessions/{user_email}")
async def get_user_sessions(user_email: str):
    """Get all sessions for a user"""
    user_email = user_email.lower().strip()
    sessions = [
        {
            "session_id": session["session_id"],
            "created_at": session["created_at"],
            "message_count": len(get_chat_history(user_email, session["session_id"]))
        }
        for key, session in USER_SESSIONS.items()
        if key.startswith(f"{user_email}:")
    ]
    
    return {"user_email": user_email, "sessions": sessions}


# ==================== TASK MANAGEMENT ENDPOINTS ====================

@app.post("/api/create-task-with-users")
async def create_task_with_users(request: dict):
    """Create task and assign to multiple users"""
    try:
        title = request.get("title", "")
        due_date = request.get("due_date", "")
        description = request.get("description", "")
        priority = request.get("priority", "medium")
        tags = request.get("tags", "")
        assigned_emails = request.get("assigned_emails", "")  # comma-separated
        created_by = request.get("created_by", "")
        
        if not title:
            return {"success": False, "message": "Thiếu tiêu đề task"}
        
        if not created_by:
            return {"success": False, "message": "Thiếu thông tin người tạo"}
        
        # Parse due_date if provided
        due_date_obj = None
        if due_date:
            from datetime import datetime
            try:
                due_date_obj = datetime.strptime(due_date, '%d/%m/%Y %H:%M')
            except:
                try:
                    due_date_obj = datetime.strptime(due_date, '%d/%m/%Y')
                except:
                    pass
        
        # Parse tags
        tags_list = [t.strip() for t in tags.split(',')] if tags else []
        
        # Create task
        task_id = tm.create_task(
            user_email=created_by,  # user who creates the task
            title=title,
            due_date=due_date_obj,
            description=description,
            priority=priority,
            tags=tags_list,
            assigned_to=assigned_emails,
            assigned_by=created_by
        )
        
        if task_id:
            assigned_list = assigned_emails.split(',') if assigned_emails else []
            
            # Gửi thông báo REALTIME lên UI cho người tạo task
            try:
                # Lấy danh sách tên người được assign
                assigned_names = []
                for email in assigned_list:
                    user_info = tm.get_user_by_email(email.strip())
                    if user_info:
                        name = user_info.get('full_name') or user_info.get('username') or email
                        assigned_names.append(f"**{name}**")
                    else:
                        assigned_names.append(f"**{email}**")
                
                # Tạo message content
                if len(assigned_list) > 1:
                    names_str = ", ".join(assigned_names[:3])
                    if len(assigned_names) > 3:
                        names_str += f" và {len(assigned_names) - 3} người khác"
                    message_text = f"✅ **Đã tạo task #{task_id}** và giao cho **{len(assigned_list)} người**: {names_str}\n\n📋 **{title}**"
                else:
                    message_text = f"✅ **Đã tạo task #{task_id}** và giao cho {assigned_names[0]}\n\n📋 **{title}**"
                
                # Gửi message qua session queue (nếu user đang online)
                msg_data = {
                    "author": "System",
                    "content": message_text,
                    "target_user_id": created_by.lower()
                }
                
                # Import ACTIVE_SESSION_QUEUES từ app.py
                import sys
                import os
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                
                # Try to get ACTIVE_SESSION_QUEUES from app
                try:
                    from app import ACTIVE_SESSION_QUEUES
                    user_key = created_by.lower()
                    queues_for_user = ACTIVE_SESSION_QUEUES.get(user_key, [])
                    
                    if queues_for_user:
                        # User đang online, gửi trực tiếp
                        for session_queue in queues_for_user:
                            try:
                                session_queue.put_nowait(msg_data)
                            except Exception as e:
                                logger.error(f"[API] Error pushing to session queue: {e}")
                        logger.info(f"[API] Sent task creation message to {len(queues_for_user)} active sessions of {created_by}")
                    else:
                        # User offline, lưu vào pending_messages
                        from postgres_utils import get_connection
                        import json
                        
                        message_payload = json.dumps({
                            "type": "task_created",
                            "text": message_text,
                            "task_id": task_id
                        })
                        
                        with get_connection() as conn:
                            with conn.cursor() as cursor:
                                cursor.execute(
                                    "INSERT INTO pending_messages (user_email, payload) VALUES (%s, %s)",
                                    (created_by, message_payload)
                                )
                                conn.commit()
                        logger.info(f"[API] User offline, saved pending message to PostgreSQL")
                except ImportError:
                    logger.warning("[API] Could not import ACTIVE_SESSION_QUEUES, message not sent")
                    
            except Exception as e:
                logger.error(f"[API] Error sending task creation message: {e}")
            
            return {
                "success": True,
                "message": f"✅ Đã tạo task và giao cho {len(assigned_list)} người",
                "task_id": task_id
            }
        else:
            return {"success": False, "message": "Lỗi khi tạo task"}
            
    except Exception as e:
        logger.error(f"Error creating task: {e}")
        logger.error(traceback.format_exc())
        return {"success": False, "message": f"Lỗi: {str(e)}"}


@app.post("/api/filter-user-tasks")
async def filter_user_tasks(request: dict):
    """Filter tasks by selected users"""
    try:
        # Support both single and multiple selection
        selected_emails = request.get("selected_emails", [])
        selected_email = request.get("selected_email", "")
        current_user_email = request.get("current_user_email", "")
        
        # If single email provided, convert to list
        if selected_email and not selected_emails:
            selected_emails = [selected_email]
        
        if not selected_emails:
            return {"success": False, "message": "Chưa chọn user nào", "tasks": []}
        
        # Get tasks assigned to selected users and created by current user
        all_tasks = []
        for email in selected_emails:
            tasks = tm.get_tasks(
                user_email=None,
                assigned_to=email,
                status=None
            )
            # Filter by creator
            filtered = [t for t in tasks if t.get('assigned_by') == current_user_email]
            all_tasks.extend(filtered)
        
        # Convert datetime to string for JSON
        def convert_datetime(obj):
            from datetime import datetime
            if isinstance(obj, dict):
                return {k: convert_datetime(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_datetime(item) for item in obj]
            elif isinstance(obj, datetime):
                return obj.strftime('%d/%m/%Y %H:%M')
            else:
                return obj
        
        tasks_clean = convert_datetime(all_tasks)
        
        return {
            "success": True,
            "tasks": tasks_clean,
            "count": len(tasks_clean)
        }
        
    except Exception as e:
        logger.error(f"Error filtering tasks: {e}")
        return {"success": False, "message": f"Lỗi: {str(e)}", "tasks": []}


@app.post("/api/complete-task")
async def complete_task_api(request: dict):
    """Mark task as completed"""
    try:
        task_id = request.get("task_id")
        user_email = request.get("user_email", "")
        
        if not task_id:
            return {"success": False, "message": "Thiếu task_id"}
        
        result = tm.complete_task(task_id, user_email)
        if result:
            return {"success": True, "message": "Đã hoàn thành task"}
        else:
            return {"success": False, "message": "Không thể hoàn thành task"}
    except Exception as e:
        logger.error(f"Error completing task: {e}")
        return {"success": False, "message": str(e)}


@app.post("/api/delete-task")
async def delete_task_api(request: dict):
    """Delete a task"""
    try:
        task_id = request.get("task_id")
        user_email = request.get("user_email", "")
        
        if not task_id:
            return {"success": False, "message": "Thiếu task_id"}
        
        result = tm.delete_task(task_id, user_email)
        if result:
            return {"success": True, "message": "Đã xóa task"}
        else:
            return {"success": False, "message": "Không thể xóa task"}
    except Exception as e:
        logger.error(f"Error deleting task: {e}")
        return {"success": False, "message": str(e)}


@app.post("/api/edit-task")
async def edit_task_api(request: dict):
    """Edit/update a task"""
    try:
        from datetime import datetime
        
        task_id = request.get("task_id")
        user_email = request.get("user_email", "")
        
        logger.info(f"📝 [Edit Task] task_id={task_id}, user_email={user_email}")
        logger.info(f"📝 [Edit Task] recurrence_rule={request.get('recurrence_rule')}")
        
        if not task_id:
            return {"success": False, "message": "Thiếu task_id"}
        
        # Parse due_date if provided
        due_date_str = request.get("due_date")
        due_date_obj = None
        if due_date_str:
            try:
                due_date_obj = datetime.strptime(due_date_str, '%d/%m/%Y %H:%M')
            except:
                try:
                    due_date_obj = datetime.strptime(due_date_str, '%d/%m/%Y')
                except:
                    pass
        
        # Parse tags
        tags = request.get("tags", "")
        tags_list = [t.strip() for t in tags.split(',')] if tags else []
        
        # Parse recurrence_rule
        recurrence_rule = request.get("recurrence_rule")
        
        # Parse assigned_to
        assigned_to = request.get("assigned_to", "")
        
        result = tm.update_task(
            task_id=task_id,
            user_email=user_email,
            title=request.get("title"),
            description=request.get("description"),
            due_date=due_date_obj,
            priority=request.get("priority"),
            tags=tags_list,
            assigned_to=assigned_to,
            status=request.get("status"),
            recurrence_rule=recurrence_rule
        )
        
        if result:
            return {"success": True, "message": "Đã cập nhật task"}
        else:
            return {"success": False, "message": "Không thể cập nhật task"}
    except Exception as e:
        logger.error(f"Error editing task: {e}")
        logger.error(traceback.format_exc())
        return {"success": False, "message": str(e)}


@app.post("/api/acknowledge-task")
async def acknowledge_task_api(request: dict):
    """Acknowledge/accept a task assignment"""
    try:
        task_id = request.get("task_id")
        user_email = request.get("user_email", "")
        
        if not task_id:
            return {"success": False, "message": "Thiếu task_id"}
        
        if not user_email:
            return {"success": False, "message": "Thiếu user_email"}
        
        # Sử dụng acknowledge_task() thay vì update_task()
        # Hàm này sẽ:
        # 1. Cập nhật task_acknowledgments table
        # 2. Chuyển task status từ 'pending_acceptance' -> 'in_progress'
        result = tm.acknowledge_task(
            task_id=task_id,
            user_email=user_email
        )
        
        if result:
            return {"success": True, "message": "Đã xác nhận nhận task"}
        else:
            return {"success": False, "message": "Không thể xác nhận task"}
    except Exception as e:
        logger.error(f"Error acknowledging task: {e}")
        return {"success": False, "message": str(e)}


@app.get("/api/get-users")
async def get_users_api():
    """Get all users for selection"""
    try:
        users = tm.get_all_users()
        
        # Convert to simple format
        users_clean = [
            {
                "email": u.get("email", ""),
                "name": u.get("name", u.get("email", "").split("@")[0])
            }
            for u in users
        ]
        
        return {"success": True, "users": users_clean}
    except Exception as e:
        logger.error(f"Error getting users: {e}")
        return {"success": False, "users": [], "message": str(e)}


@app.get("/api/task-acknowledgments/{task_id}")
async def get_task_acknowledgments(task_id: int):
    """Get acknowledgment status for a task"""
    try:
        # Use asyncio.to_thread to call sync task_manager functions
        acknowledgments = await asyncio.to_thread(tm.get_acknowledgment_status, task_id)
        task = await asyncio.to_thread(tm.get_task_by_id, task_id)
        
        if task:
            return {
                "success": True,
                "acknowledged": task.get("status") != "pending_acceptance",
                "status": task.get("status"),
                "acknowledgments": acknowledgments  # List of {user_email, acknowledged, acknowledged_at}
            }
        else:
            return {"success": False, "message": "Task không tồn tại"}
            
    except Exception as e:
        logger.error(f"Error getting acknowledgments: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "message": str(e)}


# =========================================================
# NOTE MANAGEMENT API
# =========================================================

@app.post("/api/notes/create", response_model=NoteCreateResponse)
async def create_note_api(request: NoteCreateRequest):
    """
    API endpoint để nhận ghi chú từ bên ngoài
    
    Flow:
    1. Nhận nội dung ghi chú + thông tin user
    2. Tự động phân loại ghi chú (nếu auto_classify=True)
    3. Lưu vào vectorstore với metadata phân loại
    4. Trả về kết quả (ID, fact_key, fact_label)
    
    Example request:
    {
        "content": "Nhớ mua sữa tươi cho bé",
        "user_email": "user@example.com",
        "is_shared": false,
        "auto_classify": true
    }
    """
    try:
        logger.info(f"[API] 📝 Nhận ghi chú từ: {request.user_email}")
        
        # Initialize vectorstore if needed
        vectorstore = await initialize_vectorstore()
        
        # Determine fact_key and fact_label
        fact_key = "general"
        fact_label = "General"
        
        if request.auto_classify:
            # Tự động phân loại bằng LLM
            try:
                # Load fact_map của user (nếu không shared)
                fact_map = {}
                if not request.is_shared:
                    from data_layer_postgres import load_fact_map
                    fact_map = load_fact_map(request.user_email)
                
                # Gọi classify function từ core_logic
                import sys
                import importlib
                
                # Import call_llm_to_classify từ core_logic
                if 'core_logic' in sys.modules:
                    core_logic = sys.modules['core_logic']
                else:
                    import core_logic
                
                # Gọi async function
                fact_key, fact_label, _ = await core_logic.call_llm_to_classify(
                    llm=llm_logic,
                    question=request.content,
                    fact_map=fact_map
                )
                
                logger.info(f"[API] 🏷️ Phân loại tự động: {fact_key} ({fact_label})")
                
                # Lưu vào fact_map
                if not request.is_shared:
                    from data_layer_postgres import save_fact_map
                    fact_map[fact_key] = {
                        "key": fact_key,
                        "label": fact_label
                    }
                    save_fact_map(request.user_email, fact_map)
                    
            except Exception as e:
                logger.warning(f"[API] ⚠️ Không thể phân loại tự động: {e}, dùng 'general'")
                fact_key = "general"
                fact_label = "General"
        else:
            # Dùng fact_key/fact_label thủ công
            if request.fact_key:
                fact_key = request.fact_key
            if request.fact_label:
                fact_label = request.fact_label
        
        # Lưu ghi chú vào vectorstore
        note_id = note_manager.save_note(
            vectorstore=vectorstore,
            content=request.content,
            user_id=request.user_email,
            fact_key=fact_key,
            fact_label=fact_label,
            is_shared=request.is_shared
        )
        
        if note_id:
            logger.info(f"[API] ✅ Đã lưu ghi chú: {note_id}")
            return NoteCreateResponse(
                success=True,
                note_id=note_id,
                fact_key=fact_key,
                fact_label=fact_label,
                message=f"✅ Đã lưu ghi chú thành công vào '{fact_label}'"
            )
        else:
            return NoteCreateResponse(
                success=False,
                note_id=None,
                fact_key=fact_key,
                fact_label=fact_label,
                message="❌ Không thể lưu ghi chú"
            )
            
    except Exception as e:
        logger.error(f"[API] ❌ Lỗi tạo ghi chú: {e}")
        import traceback
        traceback.print_exc()
        return NoteCreateResponse(
            success=False,
            note_id=None,
            fact_key="general",
            fact_label="General",
            message=f"❌ Lỗi: {str(e)}"
        )


# =========================================================
# MESSAGING & NOTIFICATIONS
# =========================================================

@app.post("/api/register-fcm-token")
async def register_fcm_token(request: dict):
    """
    Đăng ký FCM token cho user để nhận push notification.
    Frontend (mobile/web) gọi API này sau khi lấy được FCM token từ Firebase.
    
    Request body:
        user_email: Email của user
        fcm_token: FCM token từ Firebase
        device_info: (optional) Thông tin thiết bị
    """
    try:
        import sqlite3
        
        user_email = request.get("user_email", "").strip().lower()
        fcm_token = request.get("fcm_token", "").strip()
        device_info = request.get("device_info", "")
        
        if not user_email:
            return {"success": False, "message": "Thiếu user_email"}
        
        if not fcm_token:
            return {"success": False, "message": "Thiếu fcm_token"}
        
        db_path = "user_data/users.sqlite"
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create table if not exists
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fcm_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                fcm_token TEXT NOT NULL,
                device_info TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_email, fcm_token)
            )
        """)
        
        # Insert or update token
        cursor.execute("""
            INSERT INTO fcm_tokens (user_email, fcm_token, device_info, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_email, fcm_token) 
            DO UPDATE SET updated_at = CURRENT_TIMESTAMP, device_info = ?
        """, (user_email, fcm_token, device_info, device_info))
        
        conn.commit()
        conn.close()
        
        logger.info(f"✅ [FCM] Registered token for {user_email}: {fcm_token[:20]}...")
        return {"success": True, "message": "Đã đăng ký FCM token thành công"}
        
    except Exception as e:
        logger.error(f"Error registering FCM token: {e}")
        return {"success": False, "message": str(e)}


@app.post("/api/unregister-fcm-token")
async def unregister_fcm_token(request: dict):
    """
    Hủy đăng ký FCM token (khi user logout hoặc token hết hạn).
    """
    try:
        import sqlite3
        
        user_email = request.get("user_email", "").strip().lower()
        fcm_token = request.get("fcm_token", "").strip()
        
        if not fcm_token:
            return {"success": False, "message": "Thiếu fcm_token"}
        
        db_path = "user_data/users.sqlite"
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        if user_email:
            cursor.execute(
                "DELETE FROM fcm_tokens WHERE user_email = ? AND fcm_token = ?",
                (user_email, fcm_token)
            )
        else:
            cursor.execute(
                "DELETE FROM fcm_tokens WHERE fcm_token = ?",
                (fcm_token,)
            )
        
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        
        logger.info(f"🗑️ [FCM] Unregistered {deleted} token(s)")
        return {"success": True, "message": f"Đã xóa {deleted} FCM token"}
        
    except Exception as e:
        logger.error(f"Error unregistering FCM token: {e}")
        return {"success": False, "message": str(e)}


@app.post("/api/test-push-notification")
async def test_push_notification(request: dict):
    """
    Test gửi push notification cho user (chỉ dùng để debug).
    """
    try:
        if not FIREBASE_AVAILABLE:
            return {"success": False, "message": "Firebase không khả dụng"}
        
        import sqlite3
        
        user_email = request.get("user_email", "").strip().lower()
        title = request.get("title", "🔔 Test Notification")
        body = request.get("body", "Đây là thông báo test từ AI Assistant")
        
        if not user_email:
            return {"success": False, "message": "Thiếu user_email"}
        
        # Get FCM tokens for user
        db_path = "user_data/users.sqlite"
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT fcm_token FROM fcm_tokens WHERE user_email = ?", (user_email,))
        tokens = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        if not tokens:
            return {"success": False, "message": f"User {user_email} chưa đăng ký FCM token"}
        
        # Send notification
        message = messaging.MulticastMessage(
            notification=messaging.Notification(
                title=title,
                body=body
            ),
            data={
                "type": "test",
                "timestamp": str(int(time.time()))
            },
            tokens=tokens
        )
        
        response = messaging.send_multicast(message)
        
        result = {
            "success": True,
            "message": f"Đã gửi notification",
            "success_count": response.success_count,
            "failure_count": response.failure_count,
            "total_tokens": len(tokens)
        }
        
        logger.info(f"🔔 [FCM Test] Sent to {user_email}: {response.success_count}/{len(tokens)} success")
        return result
        
    except Exception as e:
        logger.error(f"Error sending test notification: {e}")
        return {"success": False, "message": str(e)}


@app.post("/api/get-pending-message")
async def get_pending_message(request: dict):
    """Get pending messages for a user (polled by Chainlit UI)"""
    try:
        import sqlite3
        import json
        
        user_email = request.get("user_email", "")
        if not user_email:
            return {"success": False, "message": None}
        
        db_path = "user_data/chainlit.db"
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Get oldest unsent message
        cursor.execute("""
            SELECT id, payload FROM pending_messages 
            WHERE user_email = ? AND sent = 0 
            ORDER BY created_at ASC 
            LIMIT 1
        """, (user_email,))
        
        row = cursor.fetchone()
        
        if row:
            message_id, payload_str = row
            payload = json.loads(payload_str)
            
            # Mark as sent
            cursor.execute("""
                UPDATE pending_messages 
                SET sent = 1, sent_at = CURRENT_TIMESTAMP 
                WHERE id = ?
            """, (message_id,))
            conn.commit()
            
            conn.close()
            logger.info(f"[API] Delivered pending message {message_id} to {user_email}")
            
            return {
                "success": True,
                "message": payload
            }
        else:
            conn.close()
            return {"success": False, "message": None}
            
    except Exception as e:
        logger.error(f"[API] Error getting pending message: {e}")
        return {"success": False, "message": None}


# =========================================================
# TASK ASSIGNMENT NOTIFICATION
# =========================================================

def send_assignment_notification(
    task_id: int,
    task_title: str,
    task_description: str,
    assigned_emails: Union[str, List[str]],
    assigned_by_email: str
):
    """
    Gửi thông báo cho các users được assign task
    - Gửi realtime message vào session queue nếu user online
    - Lưu vào pending_messages nếu offline
    - Gửi FCM notification (nếu có)
    
    Args:
        task_id: ID của task
        task_title: Tiêu đề task
        task_description: Mô tả task
        assigned_emails: Email hoặc list emails của users được assign
        assigned_by_email: Email của người assign task
    """
    try:
        # Normalize assigned_emails to list
        if isinstance(assigned_emails, str):
            emails_list = [email.strip() for email in assigned_emails.split(',')]
        else:
            emails_list = assigned_emails
        
        # Get assigner info
        assigner_info = tm.get_user_by_email(assigned_by_email)
        assigner_name = assigner_info.get('full_name') or assigner_info.get('username') or assigned_by_email if assigner_info else assigned_by_email
        
        # Send notification to each assigned user
        for email in emails_list:
            try:
                user_key = email.lower()
                
                # Create notification message
                message_text = f"📋 **Công việc mới được giao**\n\n**{task_title}**\n\n👤 Người giao: {assigner_name}\n\n⚠️ **Vui lòng xác nhận nhận task!**"
                
                msg_data = {
                    "author": "System",
                    "content": message_text,
                    "target_user_id": user_key,
                    "metadata": {
                        "type": "task_assignment",
                        "task_id": task_id,
                        "requires_acknowledgment": True
                    }
                }
                
                # Try to send to active sessions
                try:
                    from app import ACTIVE_SESSION_QUEUES
                    queues_for_user = ACTIVE_SESSION_QUEUES.get(user_key, [])
                    
                    if queues_for_user:
                        # User online - send to all active sessions
                        for session_queue in queues_for_user:
                            try:
                                session_queue.put_nowait(msg_data)
                            except Exception as e:
                                logger.error(f"[Assignment] Error pushing to session queue: {e}")
                        logger.info(f"[Assignment] ✅ Sent to {len(queues_for_user)} active sessions of {email}")
                    else:
                        # User offline - save to pending_messages
                        raise ImportError("User offline")
                        
                except (ImportError, Exception) as e:
                    # User offline or error - save to pending_messages (PostgreSQL)
                    from postgres_utils import get_connection
                    import json
                    
                    message_payload = json.dumps({
                        "type": "task_assignment",
                        "text": message_text,
                        "task_id": task_id,
                        "requires_acknowledgment": True
                    })
                    
                    with get_connection() as conn:
                        with conn.cursor() as cursor:
                            cursor.execute(
                                "INSERT INTO pending_messages (user_email, payload) VALUES (%s, %s)",
                                (user_key, message_payload)
                            )
                            conn.commit()
                    logger.info(f"[Assignment] 💾 User {email} offline, saved to pending_messages (PostgreSQL)")
                
            except Exception as e:
                logger.error(f"[Assignment] Error notifying {email}: {e}")
        
        # Send FCM notification (optional, if available)
        if FIREBASE_AVAILABLE:
            try:
                from postgres_utils import get_connection
                
                # Get FCM tokens for assigned users (from PostgreSQL)
                with get_connection() as conn:
                    with conn.cursor() as cursor:
                        placeholders = ','.join(['%s'] * len(emails_list))
                        query = f"SELECT fcm_token FROM fcm_tokens WHERE user_email IN ({placeholders})"
                        cursor.execute(query, emails_list)
                        tokens = [row[0] for row in cursor.fetchall()]
                
                if tokens:
                    message = messaging.MulticastMessage(
                        notification=messaging.Notification(
                            title=f"📋 Công việc mới từ {assigner_name}",
                            body=f"{task_title[:80]}..."
                        ),
                        data={
                            "type": "task_assignment",
                            "task_id": str(task_id),
                            "title": task_title,
                            "requires_acknowledgment": "true"
                        },
                        tokens=tokens
                    )
                    
                    response = messaging.send_multicast(message)
                    logger.info(f"[Assignment] 🔥 FCM sent: {response.success_count}/{len(tokens)} success")
            except Exception as e:
                logger.warning(f"[Assignment] FCM error (non-critical): {e}")
                
    except Exception as e:
        logger.error(f"[Assignment] ⚠️ Error sending notification: {e}")
        import traceback
        traceback.print_exc()


# =========================================================
# NOTE API WITH ATTACHMENTS
# =========================================================

# Import và đăng ký Note API routes (với file attachments)
try:
    from note_api import register_note_routes
    register_note_routes(app)
    logger.info("✅ Note API routes registered (with attachments support)")
except ImportError as e:
    logger.warning(f"⚠️ Note API not available: {e}")
except Exception as e:
    logger.error(f"❌ Error registering Note API: {e}")


# =========================================================
# MAIN ENTRY POINT
# =========================================================

if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("🚀 Starting AI Assistant API Server")
    print("=" * 60)
    print("📍 Server: http://localhost:8000")
    print("📚 Docs: http://localhost:8000/docs")
    print("=" * 60)
    
    # Đọc port từ environment variable, mặc định 9001
    api_port = int(os.getenv("API_SERVER_PORT", "9001"))
    
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=api_port,
        reload=True,
        log_level="info"
    )
