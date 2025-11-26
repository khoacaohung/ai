# ui_chainlit.py
# Frontend Chainlit - Gọi API backend và hiển thị giao diện
# Pure UI layer - No business logic

import os
import json
import uuid
import asyncio
import sqlite3
import requests
from typing import Optional, Dict, Any
from datetime import datetime
import chainlit as cl
from dotenv import load_dotenv
from werkzeug.security import check_password_hash

# =========================================================
# CONFIGURATION
# =========================================================
load_dotenv()

# API Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
CHAT_ENDPOINT = f"{API_BASE_URL}/chat"

# Database paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USER_DATA_ROOT = os.path.join(BASE_DIR, "user_data")
USERS_DB_FILE = os.path.join(USER_DATA_ROOT, "users.sqlite")

os.makedirs(USER_DATA_ROOT, exist_ok=True)

# =========================================================
# DATABASE HELPERS
# =========================================================

def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    """Get user from SQLite database"""
    try:
        conn = sqlite3.connect(USERS_DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT email, password_hash, name, is_admin FROM users WHERE LOWER(email) = LOWER(?)",
            (email,)
        )
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None
        
    except Exception as e:
        print(f"❌ Error getting user: {e}")
        return None

def verify_password(email: str, password: str) -> bool:
    """Verify user password"""
    user = get_user_by_email(email)
    if not user:
        return False
    
    password_hash = user.get("password_hash")
    if not password_hash:
        return False
    
    return check_password_hash(password_hash, password)

# =========================================================
# CHAINLIT AUTHENTICATION
# =========================================================

@cl.password_auth_callback
def auth_callback(username: str, password: str):
    """
    Chainlit authentication callback
    Returns user object if authentication successful, None otherwise
    """
    # Validate credentials
    if not username or not password:
        return None
    
    # Verify against database
    if verify_password(username, password):
        user_data = get_user_by_email(username)
        
        # Return Chainlit User object
        return cl.User(
            identifier=username.lower(),
            metadata={
                "name": user_data.get("name", ""),
                "is_admin": user_data.get("is_admin", 0),
                "role": "admin" if user_data.get("is_admin") == 1 else "user"
            }
        )
    
    return None

# =========================================================
# CHAT PROFILES (MODES)
# =========================================================

@cl.set_chat_profiles
async def chat_profiles():
    """Define chat profiles (modes)"""
    return [
        cl.ChatProfile(
            name="AGENT",
            markdown_description="🤖 **Trợ lý AI**\n\nGhi chú, task, RAG, nhắc nhở",
            icon="https://api.dicebear.com/7.x/bottts/svg?seed=agent"
        ),
        cl.ChatProfile(
            name="SELL",
            markdown_description="🛍️ **Bán hàng**\n\nTìm sản phẩm, doanh số, đơn hàng",
            icon="https://api.dicebear.com/7.x/bottts/svg?seed=sales"
        )
    ]

# =========================================================
# SESSION INITIALIZATION
# =========================================================

@cl.on_chat_start
async def on_chat_start():
    """Initialize chat session"""
    try:
        # Get user info
        user = cl.user_session.get("user")
        if not user:
            await cl.Message(content="❌ Lỗi: Không tìm thấy thông tin user.").send()
            return
        
        user_email = user.identifier.lower()
        user_name = user.metadata.get("name", user_email)
        is_admin = user.metadata.get("is_admin", 0) == 1
        
        # Get chat profile (mode)
        chat_profile = cl.user_session.get("chat_profile", "AGENT")
        
        # Generate session ID
        session_id = str(uuid.uuid4())
        
        # Store in session
        cl.user_session.set("user_email", user_email)
        cl.user_session.set("user_name", user_name)
        cl.user_session.set("is_admin", is_admin)
        cl.user_session.set("session_id", session_id)
        cl.user_session.set("mode", chat_profile)
        cl.user_session.set("chat_history", [])
        
        # Welcome message
        mode_emoji = "🤖" if chat_profile == "AGENT" else "🛍️"
        mode_name = "Trợ lý AI" if chat_profile == "AGENT" else "Bán hàng"
        
        welcome_msg = f"""👋 **Xin chào {user_name}!**

{mode_emoji} Bạn đang ở chế độ: **{mode_name}**

🔹 Tôi có thể giúp gì cho bạn?"""
        
        if is_admin:
            welcome_msg += "\n\n🔑 *Bạn có quyền Admin*"
        
        await cl.Message(content=welcome_msg).send()
        
        print(f"✅ [UI] Session started: {user_email} (mode: {chat_profile}, session: {session_id})")
        
    except Exception as e:
        print(f"❌ [UI] Error in on_chat_start: {e}")
        await cl.Message(content=f"❌ Lỗi khởi tạo: {str(e)}").send()

@cl.on_chat_resume
async def on_chat_resume(thread: Dict):
    """Resume previous chat session"""
    try:
        user = cl.user_session.get("user")
        if not user:
            return
        
        user_email = user.identifier.lower()
        
        # Get thread metadata
        metadata = thread.get("metadata", {})
        chat_profile = metadata.get("chat_profile", "AGENT")
        
        # Generate new session ID for resumed chat
        session_id = str(uuid.uuid4())
        
        # Store in session
        cl.user_session.set("user_email", user_email)
        cl.user_session.set("session_id", session_id)
        cl.user_session.set("mode", chat_profile)
        cl.user_session.set("chat_history", [])
        
        print(f"✅ [UI] Chat resumed: {user_email} (mode: {chat_profile})")
        
    except Exception as e:
        print(f"❌ [UI] Error in on_chat_resume: {e}")

# =========================================================
# STREAMING API CALL
# =========================================================

async def stream_api_response(
    message: str,
    user_email: str,
    session_id: str,
    mode: str,
    chat_history: list,
    msg_element: cl.Message
) -> str:
    """
    Call backend API with streaming and update UI token by token
    
    Returns:
        Final complete response
    """
    try:
        # Prepare request payload
        payload = {
            "message": message,
            "session_id": session_id,
            "user_email": user_email,
            "stream": True,
            "mode": mode,
            "history": chat_history
        }
        
        # Make streaming request
        with requests.post(
            CHAT_ENDPOINT,
            json=payload,
            stream=True,
            timeout=120
        ) as response:
            
            if not response.ok:
                error_msg = f"❌ Lỗi API: {response.status_code}"
                await msg_element.stream_token(error_msg)
                return error_msg
            
            full_response = ""
            
            # Parse SSE stream
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                
                # SSE format: "data: {...}"
                if line.startswith("data: "):
                    data_str = line[6:]  # Remove "data: " prefix
                    
                    try:
                        data = json.loads(data_str)
                        token = data.get("token", "")
                        done = data.get("done", False)
                        error = data.get("error")
                        
                        if error:
                            await msg_element.stream_token(f"\n\n{error}")
                            full_response += f"\n\n{error}"
                            break
                        
                        if token:
                            await msg_element.stream_token(token)
                            full_response += token
                        
                        if done:
                            # Get final response if provided
                            final = data.get("full_response")
                            if final:
                                full_response = final
                            break
                    
                    except json.JSONDecodeError as e:
                        print(f"⚠️ [UI] JSON decode error: {e}, line: {line}")
                        continue
            
            return full_response
    
    except requests.exceptions.Timeout:
        error_msg = "❌ Timeout: API không phản hồi trong 120 giây"
        await msg_element.stream_token(error_msg)
        return error_msg
    
    except requests.exceptions.ConnectionError:
        error_msg = "❌ Lỗi kết nối: Không thể kết nối đến API server"
        await msg_element.stream_token(error_msg)
        return error_msg
    
    except Exception as e:
        error_msg = f"❌ Lỗi: {str(e)}"
        await msg_element.stream_token(error_msg)
        print(f"❌ [UI] Streaming error: {e}")
        return error_msg

# =========================================================
# MESSAGE HANDLER
# =========================================================

@cl.on_message
async def on_message(message: cl.Message):
    """
    Handle incoming user messages
    Calls backend API with streaming
    """
    try:
        # Get session info
        user_email = cl.user_session.get("user_email")
        session_id = cl.user_session.get("session_id")
        mode = cl.user_session.get("mode", "AGENT")
        chat_history = cl.user_session.get("chat_history", [])
        
        if not user_email or not session_id:
            await cl.Message(content="❌ Lỗi: Session không hợp lệ. Vui lòng F5.").send()
            return
        
        user_input = message.content.strip()
        if not user_input:
            return
        
        # Add user message to history
        chat_history.append({
            "role": "user",
            "content": user_input
        })
        
        # Create response message
        msg = cl.Message(content="")
        await msg.send()
        
        # Stream response from API
        final_response = await stream_api_response(
            message=user_input,
            user_email=user_email,
            session_id=session_id,
            mode=mode,
            chat_history=chat_history,
            msg_element=msg
        )
        
        # Update message
        await msg.update()
        
        # Add assistant response to history
        chat_history.append({
            "role": "assistant",
            "content": final_response
        })
        
        # Update session
        cl.user_session.set("chat_history", chat_history)
        
        print(f"✅ [UI] Message processed: {user_email} -> {user_input[:50]}...")
        
    except Exception as e:
        print(f"❌ [UI] Error in on_message: {e}")
        await cl.Message(content=f"❌ Lỗi xử lý tin nhắn: {str(e)}").send()

# =========================================================
# SETTINGS
# =========================================================

@cl.set_starters
async def set_starters():
    """Define starter prompts"""
    return [
        cl.Starter(
            label="Lưu thông tin",
            message="Hãy lưu thông tin: Cuộc họp với khách hàng ABC vào 15h chiều nay",
            icon="/public/avatars/note.svg"
        ),
        cl.Starter(
            label="Tìm kiếm",
            message="Tìm thông tin về cuộc họp tuần trước",
            icon="/public/avatars/search.svg"
        ),
        cl.Starter(
            label="Tạo task",
            message="Tạo task: Gọi điện cho khách hàng XYZ vào ngày mai",
            icon="/public/avatars/task.svg"
        ),
        cl.Starter(
            label="Tìm sản phẩm",
            message="Tìm sản phẩm máy lạnh inverter",
            icon="/public/avatars/product.svg"
        )
    ]

# =========================================================
# MAIN ENTRY POINT
# =========================================================

if __name__ == "__main__":
    print("=" * 60)
    print("🎨 Starting Chainlit UI")
    print("=" * 60)
    print(f"📍 API Server: {API_BASE_URL}")
    print("📍 UI: http://localhost:8001")
    print("=" * 60)
    print("⚠️  Make sure API server is running on port 8000!")
    print("=" * 60)

