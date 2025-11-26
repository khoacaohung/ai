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
from langchain.agents import AgentExecutor

# Other imports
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
import task_manager as tm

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
    model="gpt-4-1106-preview", 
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
        # Get session context from global state (will be set during agent execution)
        session_context = asyncio.current_task().get_name().split("::")
        if len(session_context) >= 2:
            user_email = session_context[0]
            session_id = session_context[1]
        else:
            return "❌ Lỗi: Không tìm thấy thông tin session"
        
        # Get vectorstore
        session = get_or_create_session(user_email, session_id)
        vectorstore = session.get("vectorstore")
        
        if not vectorstore:
            return "❌ Lỗi: VectorStore chưa được khởi tạo"
        
        # Save to vector DB
        metadata = {
            "user_email": user_email,
            "type": "note",
            "timestamp": datetime.now(VN_TZ).isoformat(),
            "source": "user_input"
        }
        
        doc_id = str(uuid.uuid4())
        vectorstore.add_texts(
            texts=[user_note],
            metadatas=[metadata],
            ids=[doc_id]
        )
        
        logger.info(f"✅ Saved note for {user_email}: {user_note[:50]}...")
        return f"✅ Đã lưu thông tin vào bộ nhớ (ID: {doc_id})"
        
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
        Kết quả tìm kiếm
    """
    try:
        # Get session context
        session_context = asyncio.current_task().get_name().split("::")
        if len(session_context) >= 2:
            user_email = session_context[0]
            session_id = session_context[1]
        else:
            return "❌ Lỗi: Không tìm thấy thông tin session"
        
        session = get_or_create_session(user_email, session_id)
        vectorstore = session.get("vectorstore")
        
        if not vectorstore:
            return "❌ Lỗi: VectorStore chưa được khởi tạo"
        
        # Search vector DB
        results = vectorstore.similarity_search(
            query,
            k=5,
            filter={"user_email": user_email}
        )
        
        if not results:
            return "❌ Không tìm thấy thông tin liên quan"
        
        # Format results
        output = "🔍 **Kết quả tìm kiếm:**\n\n"
        for i, doc in enumerate(results, 1):
            content = decode_utf8_safe(doc.page_content)
            timestamp = doc.metadata.get("timestamp", "N/A")
            output += f"{i}. {content}\n   📅 {timestamp}\n\n"
        
        return output
        
    except Exception as e:
        logger.error(f"❌ Error in tim_kiem_thong_tin: {e}")
        return f"❌ Lỗi khi tìm kiếm: {str(e)}"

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
        # Get session context
        session_context = asyncio.current_task().get_name().split("::")
        if len(session_context) >= 2:
            user_email = session_context[0]
        else:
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
        # Get session context
        session_context = asyncio.current_task().get_name().split("::")
        if len(session_context) >= 2:
            user_email = session_context[0]
        else:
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
                tim_kiem_san_pham,
                tao_task,
                xem_task
            ]
        
        # Create system prompt
        system_prompt = """Bạn là trợ lý AI thông minh của Oshima. Bạn có thể:
        
1. Lưu và tìm kiếm thông tin
2. Quản lý task/công việc
3. Tìm kiếm sản phẩm
4. Trả lời câu hỏi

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
    # Set task name for tool context
    task = asyncio.current_task()
    task.set_name(f"{user_email}::{session_id}")
    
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

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
async def chat_endpoint(request: ChatRequest):
    """
    Main chat endpoint with dual-mode support:
    - stream=True: Server-Sent Events (SSE) for token-by-token streaming
    - stream=False: Single JSON response
    """
    try:
        user_email = request.user_email.lower().strip()
        session_id = request.session_id
        user_input = request.message.strip()
        mode = request.mode
        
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
        if request.stream:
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
        import task_manager as tm
        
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
        import task_manager as tm
        
        selected_emails = request.get("selected_emails", [])
        current_user_email = request.get("current_user_email", "")
        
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
        import task_manager as tm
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
        import task_manager as tm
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
        import task_manager as tm
        from datetime import datetime
        
        task_id = request.get("task_id")
        user_email = request.get("user_email", "")
        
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
        
        result = tm.update_task(
            task_id=task_id,
            user_email=user_email,
            title=request.get("title"),
            description=request.get("description"),
            due_date=due_date_obj,
            priority=request.get("priority"),
            tags=tags_list,
            status=request.get("status")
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
        import task_manager as tm
        
        task_id = request.get("task_id")
        user_email = request.get("user_email", "")
        
        if not task_id:
            return {"success": False, "message": "Thiếu task_id"}
        
        # Update task status to 'pending' (accepted)
        result = tm.update_task(
            task_id=task_id,
            user_email=user_email,
            status="pending"
        )
        
        if result:
            return {"success": True, "message": "Đã chấp nhận task"}
        else:
            return {"success": False, "message": "Không thể chấp nhận task"}
    except Exception as e:
        logger.error(f"Error acknowledging task: {e}")
        return {"success": False, "message": str(e)}


@app.get("/api/get-users")
async def get_users_api():
    """Get all users for selection"""
    try:
        import task_manager as tm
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
        from postgres_utils import get_connection, release_connection
        
        # Get task details
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT status, assigned_to, assigned_by 
            FROM tasks 
            WHERE id = %s
        """, (task_id,))
        
        result = cursor.fetchone()
        cursor.close()
        release_connection(conn)
        
        if result:
            status, assigned_to, assigned_by = result
            return {
                "success": True,
                "acknowledged": status != "pending_acceptance",
                "status": status
            }
        else:
            return {"success": False, "message": "Task không tồn tại"}
            
    except Exception as e:
        logger.error(f"Error getting acknowledgments: {e}")
        return {"success": False, "message": str(e)}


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
    
    # Đọc port từ environment variable, mặc định 8001
    api_port = int(os.getenv("API_SERVER_PORT", "8001"))
    
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=api_port,
        reload=True,
        log_level="info"
    )
