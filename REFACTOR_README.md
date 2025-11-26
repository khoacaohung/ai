# 🚀 Hướng Dẫn Sử Dụng Kiến Trúc Client-Server Mới

## 📋 Tổng Quan

Ứng dụng đã được refactor thành mô hình **Client-Server** riêng biệt:

- **Backend (`api_server.py`)**: FastAPI server xử lý tất cả logic AI, LLM, Tools, RAG, Memory
- **Frontend (`ui_chainlit.py`)**: Chainlit UI thuần túy, chỉ hiển thị giao diện và gọi API

## 🎯 Ưu Điểm Của Kiến Trúc Mới

### 1. **Tách Biệt Logic và UI**
- Backend chứa toàn bộ business logic
- Frontend chỉ lo hiển thị và tương tác người dùng
- Dễ maintain, debug, và scale

### 2. **Dual-Mode Support**
- **Streaming Mode** (`stream=True`): Hiệu ứng gõ chữ từng token (cho Chainlit UI)
- **Non-Streaming Mode** (`stream=False`): Response JSON hoàn chỉnh (cho Rocket.Chat/Mattermost)

### 3. **Multi-User Session Management**
- Mỗi user có session riêng biệt
- Context và memory được lưu trữ độc lập
- Hỗ trợ concurrent users

### 4. **Dễ Tích Hợp**
- Backend API chuẩn REST
- Có thể tích hợp với bất kỳ frontend nào
- Sẵn sàng cho Rocket.Chat, Mattermost, Telegram, etc.

## 📦 Cài Đặt

### Bước 1: Cài Đặt Dependencies

#### Backend (API Server):
```powershell
pip install -r requirements_api.txt
```

#### Frontend (UI Server):
```powershell
pip install -r requirements_ui.txt
```

Hoặc cài tất cả cùng lúc:
```powershell
pip install -r requirements_api.txt
pip install -r requirements_ui.txt
```

### Bước 2: Cấu Hình Environment Variables

Tạo file `.env` với nội dung:
```env
# OpenAI API Key (BẮT BUỘC)
OPENAI_API_KEY=your-openai-api-key-here

# PostgreSQL Connection (Nếu dùng PostgreSQL)
DATABASE_URL=postgresql://user:password@localhost:5432/dbname

# API Base URL (Mặc định: http://localhost:8000)
API_BASE_URL=http://localhost:8000
```

## 🚀 Chạy Ứng Dụng

### Phương Án 1: Chạy Từng Server Riêng

#### Terminal 1 - Backend API:
```powershell
.\start_api_server.ps1
```
API sẽ chạy tại: `http://localhost:8000`

#### Terminal 2 - Frontend UI:
```powershell
.\start_ui_server.ps1
```
UI sẽ chạy tại: `http://localhost:8001`

### Phương Án 2: Chạy Cả 2 Server Cùng Lúc (Khuyên Dùng)

```powershell
.\start_both_servers.ps1
```

Script sẽ tự động:
1. Mở terminal mới cho API server (port 8000)
2. Đợi 5 giây
3. Mở terminal mới cho UI server (port 8001)

### Phương Án 3: Chạy Thủ Công (Cho Linux/Mac)

#### Backend:
```bash
python api_server.py
```

#### Frontend:
```bash
chainlit run ui_chainlit.py --port 8001
```

## 🔗 API Endpoints

### 1. Health Check
```bash
GET http://localhost:8000/
GET http://localhost:8000/health
```

### 2. Chat (Streaming Mode)
```bash
POST http://localhost:8000/chat
Content-Type: application/json

{
  "message": "Xin chào",
  "session_id": "unique-session-id",
  "user_email": "user@example.com",
  "stream": true,
  "mode": "AGENT",
  "history": []
}
```

Response: **Server-Sent Events (SSE)** stream
```
data: {"token": "X", "done": false}
data: {"token": "i", "done": false}
data: {"token": "n", "done": false}
...
data: {"token": "", "done": true, "full_response": "Xin chào! Tôi có thể giúp gì?"}
```

### 3. Chat (Non-Streaming Mode)
```bash
POST http://localhost:8000/chat
Content-Type: application/json

{
  "message": "Xin chào",
  "session_id": "unique-session-id",
  "user_email": "user@example.com",
  "stream": false,
  "mode": "AGENT",
  "history": []
}
```

Response: **JSON**
```json
{
  "response": "Xin chào! Tôi có thể giúp gì?",
  "session_id": "unique-session-id",
  "intermediate_steps": null
}
```

### 4. Clear Session
```bash
POST http://localhost:8000/clear-session
Content-Type: application/json

{
  "user_email": "user@example.com",
  "session_id": "session-to-clear"
}
```

### 5. Get User Sessions
```bash
GET http://localhost:8000/sessions/user@example.com
```

## 🎨 Frontend Features

### 1. **Chat Profiles (Modes)**
- **AGENT Mode**: Ghi chú, task, RAG, nhắc nhở
- **SELL Mode**: Tìm sản phẩm, doanh số, đơn hàng

### 2. **Authentication**
- Login với email/password
- User data lưu trong SQLite (`users.sqlite`)

### 3. **Streaming UI**
- Hiển thị response từng token
- Hiệu ứng gõ chữ mượt mà

### 4. **Session Management**
- Mỗi conversation có session ID riêng
- Chat history được lưu trữ

## 🔧 Troubleshooting

### Lỗi: "Connection refused" khi UI gọi API

**Nguyên nhân**: API server chưa chạy hoặc chạy sai port

**Giải pháp**:
1. Kiểm tra API server đang chạy: `http://localhost:8000/health`
2. Kiểm tra port trong file `.env`:
   ```env
   API_BASE_URL=http://localhost:8000
   ```

### Lỗi: "Module not found"

**Nguyên nhân**: Thiếu dependencies

**Giải pháp**:
```powershell
pip install -r requirements_api.txt
pip install -r requirements_ui.txt
```

### Lỗi: Font tiếng Việt bị lỗi

**Nguyên nhân**: Encoding issue

**Giải pháp**: Scripts `.ps1` đã tự động set UTF-8. Nếu vẫn lỗi:
```powershell
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
```

### Lỗi: PostgreSQL connection failed

**Nguyên nhân**: PostgreSQL chưa cài hoặc connection string sai

**Giải pháp**:
1. Kiểm tra PostgreSQL đang chạy
2. Kiểm tra connection string trong `.env`
3. Đảm bảo pgvector extension đã được cài:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```

## 📝 Tích Hợp Với Các Platform Khác

### 1. Rocket.Chat / Mattermost

Sử dụng **Non-Streaming Mode**:

```python
import requests

def send_to_ai(message, user_email):
    response = requests.post(
        "http://localhost:8000/chat",
        json={
            "message": message,
            "session_id": f"rocketchat_{user_email}",
            "user_email": user_email,
            "stream": False,  # ← Non-streaming
            "mode": "AGENT"
        }
    )
    
    data = response.json()
    return data["response"]
```

### 2. Telegram Bot

```python
import requests
from telegram import Update
from telegram.ext import Application, MessageHandler

async def handle_message(update: Update, context):
    user_message = update.message.text
    user_id = str(update.effective_user.id)
    
    response = requests.post(
        "http://localhost:8000/chat",
        json={
            "message": user_message,
            "session_id": f"telegram_{user_id}",
            "user_email": f"{user_id}@telegram",
            "stream": False,
            "mode": "AGENT"
        }
    )
    
    ai_response = response.json()["response"]
    await update.message.reply_text(ai_response)
```

### 3. Web Frontend (React/Vue)

```javascript
// Streaming với EventSource
const eventSource = new EventSource('http://localhost:8000/chat', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    message: "Hello",
    session_id: "web_session_123",
    user_email: "user@example.com",
    stream: true,
    mode: "AGENT"
  })
});

eventSource.onmessage = (event) => {
  const data = JSON.parse(event.data);
  
  if (data.done) {
    console.log("Complete:", data.full_response);
    eventSource.close();
  } else {
    console.log("Token:", data.token);
    // Append to UI
  }
};
```

## 📚 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                         Frontend                             │
├─────────────────────────────────────────────────────────────┤
│  ui_chainlit.py (Port 8001)                                 │
│  - Chainlit UI                                               │
│  - Authentication                                            │
│  - Streaming Display                                         │
│  - Chat History                                              │
└────────────────┬────────────────────────────────────────────┘
                 │ HTTP/SSE
                 ▼
┌─────────────────────────────────────────────────────────────┐
│                         Backend                              │
├─────────────────────────────────────────────────────────────┤
│  api_server.py (Port 8000)                                  │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  FastAPI Endpoints                                   │   │
│  │  - POST /chat (streaming & non-streaming)           │   │
│  │  - GET /health                                        │   │
│  │  - POST /clear-session                               │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  AI Components                                       │   │
│  │  - OpenAI LLM (GPT-4)                               │   │
│  │  - BGE-M3 Embeddings                                │   │
│  │  - LangChain Agent                                   │   │
│  │  - Tools (luu_thong_tin, tim_kiem, etc.)          │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Data Layer                                          │   │
│  │  - PostgreSQL (pgvector)                            │   │
│  │  - Session Management                                │   │
│  │  - Chat History                                      │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## 🎉 Kết Luận

Với kiến trúc mới này:
- ✅ Backend và Frontend hoàn toàn tách biệt
- ✅ Dễ dàng tích hợp với nhiều platform
- ✅ Hỗ trợ cả streaming và non-streaming
- ✅ Multi-user session management
- ✅ Scalable và maintainable

**Happy Coding! 🚀**

