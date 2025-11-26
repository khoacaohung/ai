# 🚀 Kế Hoạch Refactor App.py → Client-Server

## 📊 Phân Tích App.py (11,016 dòng)

### Cấu trúc hiện tại:
```
app.py (MONOLITH)
├── Imports (Chainlit + LangChain + Tools)
├── Global Config (Env, Paths, Constants)
├── Database Functions (SQLite User DB)
├── Chainlit Decorators (@cl.on_chat_start, @cl.on_message, etc.)
├── Tools Definition (@tool decorators - 30+ tools)
├── Agent Setup (OpenAI Tools Agent)
├── Helper Functions (Parse, Format, etc.)
└── Scheduler Jobs (APScheduler)
```

## 🎯 Mục Tiêu Refactor

### api_server.py (Backend - NO Chainlit)
```python
# CHỨA:
✅ Tools (@tool decorators - LangChain tools)
✅ Agent Executor (AgentExecutor)
✅ LLM (ChatOpenAI)
✅ VectorStore (PGVector)
✅ Business Logic (save_note, search_note, etc.)
✅ Helper Functions (pure Python)
✅ FastAPI Endpoints

# KHÔNG CHỨA:
❌ Chainlit imports (NO import chainlit)
❌ @cl.on_message, @cl.on_chat_start
❌ cl.Message, cl.user_session
❌ UI rendering logic
```

### ui_chainlit.py (Frontend - ONLY UI)
```python
# CHỨA:
✅ Chainlit Decorators (@cl.on_chat_start, @cl.on_message)
✅ UI Rendering (cl.Message().send())
✅ Session Management (cl.user_session)
✅ API Calls (requests to api_server.py)
✅ File Upload Handling
✅ Action Callbacks (@cl.action_callback)

# KHÔNG CHỨA:
❌ LangChain Agent
❌ Tools Definition
❌ Business Logic
❌ Database Operations (trừ auth)
```

## 📝 Các Thành Phần Cần Tách

### 1. Tools (30+ tools trong app.py)
| Tool | Hiện tại | Chuyển sang |
|------|----------|-------------|
| `luu_thong_tin` | app.py | api_server.py |
| `hoi_thong_tin` (RAG) | app.py | api_server.py |
| `tim_kiem_file` | app.py | api_server.py |
| `dat_lich_nhac_nho` | app.py | api_server.py |
| `dat_lich_cong_viec` | app.py | api_server.py |
| `xoa_ghi_chu` | app.py | api_server.py |
| `searchlistproductnew` | app.py | api_server.py |
| `get_product_detail` | app.py | api_server.py |
| ... (25+ tools nữa) | app.py | api_server.py |

### 2. Chainlit Callbacks
| Callback | Giữ lại | Cần sửa |
|----------|---------|---------|
| `@cl.on_chat_start` | ui_chainlit.py | ✅ Đã có, cần bổ sung |
| `@cl.on_message` | ui_chainlit.py | ✅ Đã có, cần bổ sung |
| `@cl.on_chat_resume` | ui_chainlit.py | ✅ Đã có |
| `@cl.action_callback("delete_file")` | ui_chainlit.py | ❌ Chưa có - cần thêm |
| `@cl.action_callback("delete_note")` | ui_chainlit.py | ❌ Chưa có - cần thêm |
| `@cl.action_callback("complete_task")` | ui_chainlit.py | ❌ Chưa có - cần thêm |
| ... (10+ action callbacks) | ui_chainlit.py | ❌ Chưa có - cần thêm |

### 3. Helper Functions
| Function | Loại | Đích đến |
|----------|------|----------|
| `_sanitize_email_for_path()` | Pure Python | api_server.py |
| `load_user_fact_dict()` | Pure Python | api_server.py |
| `save_user_fact_dict()` | Pure Python | api_server.py |
| `_llm_parse_dt()` | LLM Helper | api_server.py |
| `_html_to_markdown_parser()` | Pure Python | api_server.py |
| `ui_show_all_memory()` | UI Function | ui_chainlit.py (gọi API) |
| `ui_show_active_files()` | UI Function | ui_chainlit.py (gọi API) |
| ... | ... | ... |

## 🔄 Workflow Communication

### Request Flow (UI → API → UI):
```
1. User input → ui_chainlit.py @cl.on_message
2. ui_chainlit.py POST /chat → api_server.py
3. api_server.py:
   - Initialize agent với tools
   - Execute agent.ainvoke()
   - Stream response (SSE)
4. ui_chainlit.py nhận stream → cl.Message.stream_token()
5. Display to user
```

### Ví dụ: Lưu file workflow
```
1. User upload file → ui_chainlit.py @cl.on_message
2. ui_chainlit.py POST /upload-file → api_server.py
3. api_server.py:
   - Save file to disk
   - Process & chunk (if needed)
   - Add to VectorStore
   - Return result
4. ui_chainlit.py hiển thị: "✅ Đã lưu file: abc.pdf"
```

## ⚙️ API Endpoints Cần Thiết

### api_server.py cần có:
```python
POST /chat              # Chat chính (streaming)
POST /upload-file       # Upload & process files
POST /delete-file       # Xóa file
POST /delete-note       # Xóa ghi chú
POST /list-files        # Danh sách file
POST /list-notes        # Danh sách ghi chú
POST /create-task       # Tạo task
POST /complete-task     # Hoàn thành task
POST /delete-task       # Xóa task
GET  /tasks             # Danh sách task
POST /create-reminder   # Tạo reminder
DELETE /reminder/{id}   # Xóa reminder
GET  /reminders         # Danh sách reminder
```

## 🔧 Các Thách Thức

### 1. Session Context
**Vấn đề:** Trong app.py, tools dùng `cl.user_session.get()` để lấy context.

**Giải pháp:** 
```python
# api_server.py - Pass context qua API request
@tool
def luu_thong_tin(user_note: str, context: Dict):
    user_email = context["user_email"]
    vectorstore = context["vectorstore"]
    # ... logic
```

### 2. File Upload
**Vấn đề:** Chainlit handle file upload tự động qua `message.elements`

**Giải pháp:**
```python
# ui_chainlit.py
@cl.on_message
async def on_message(message):
    if message.elements:  # Files attached
        # Upload từng file lên API
        for file in message.elements:
            files = {"file": open(file.path, "rb")}
            data = {"user_note": message.content}
            response = requests.post(f"{API}/upload-file", files=files, data=data)
```

### 3. Action Callbacks
**Vấn đề:** `@cl.action_callback` chỉ chạy trong Chainlit

**Giải pháp:**
```python
# ui_chainlit.py
@cl.action_callback("delete_file")
async def on_delete_file(action):
    doc_id = action.payload["doc_id"]
    # Call API to delete
    response = requests.post(f"{API}/delete-file", json={"doc_id": doc_id})
    # Display result
    await cl.Message(content=response.json()["message"]).send()
```

### 4. CustomElement (ImageGrid, TaskGrid, etc.)
**Vấn đề:** React components cần data từ backend

**Giải pháp:**
- Backend trả JSON data
- Frontend render CustomElement với data đó

## 📦 Thứ tự thực hiện (Priority)

### Phase 1: Core Chat (ĐANG LÀM) ✅
- [x] Basic FastAPI structure
- [x] Basic Chainlit UI
- [ ] Tools migration (30+ tools)
- [ ] Agent execution
- [ ] Streaming chat

### Phase 2: File Management
- [ ] File upload endpoint
- [ ] File list/search endpoints
- [ ] Image/File deletion
- [ ] UI file upload handler
- [ ] ImageGrid/FileGrid integration

### Phase 3: Task Management
- [ ] Task CRUD endpoints
- [ ] Task notification system
- [ ] TaskGrid component integration
- [ ] Action callbacks (complete, delete)

### Phase 4: Advanced Features
- [ ] Scheduler integration
- [ ] Push notifications
- [ ] Multi-user chat
- [ ] Session persistence

---

## 🎬 BƯỚC TIẾP THEO

Tôi sẽ bắt đầu với **Phase 1: Tools Migration**.

**Bạn có muốn tôi:**
1. ✅ **Tiếp tục ngay** - Migrate toàn bộ 30+ tools từ `app.py` sang `api_server.py`
2. ⚠️ **Chỉ làm 1 vài tools mẫu** để test trước
3. 📋 **Xem chi tiết plan** trước khi code

**Lưu ý:** Migration đầy đủ sẽ mất ~200-300 tool calls vì có 11,016 dòng code cần refactor.

