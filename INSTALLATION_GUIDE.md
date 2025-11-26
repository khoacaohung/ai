# 📦 Hướng Dẫn Cài Đặt Chi Tiết

## 🎯 Yêu Cầu Hệ Thống

### Phần Mềm Cần Thiết

- **Python**: 3.9+ (khuyến nghị 3.11)
- **PostgreSQL**: 13+ với pgvector extension
- **pip**: Latest version
- **PowerShell**: 5.1+ (cho Windows)

### Kiểm Tra Python Version

```powershell
python --version
# Output: Python 3.11.x hoặc cao hơn
```

---

## 📥 Bước 1: Clone/Setup Project

Nếu đang ở trong thư mục project:

```powershell
cd I:\AI
```

---

## 📦 Bước 2: Cài Đặt Dependencies

### Option A: Cài Đặt Tất Cả Cùng Lúc (Khuyến Nghị)

```powershell
# Cài tất cả dependencies cho cả API và UI
pip install -r requirements_api.txt
pip install -r requirements_ui.txt
```

### Option B: Cài Đặt Riêng Từng Phần

#### Backend (API Server):
```powershell
pip install -r requirements_api.txt
```

Danh sách packages chính:
- `fastapi` - Web framework
- `uvicorn` - ASGI server
- `langchain` - LLM framework
- `langchain-openai` - OpenAI integration
- `langchain-postgres` - PostgreSQL vector store
- `torch` - Deep learning (cho embeddings)
- `transformers` - NLP models
- `sentence-transformers` - BGE-M3 embeddings
- `psycopg2-binary` - PostgreSQL driver
- `pgvector` - Vector similarity search

#### Frontend (UI Server):
```powershell
pip install -r requirements_ui.txt
```

Danh sách packages chính:
- `chainlit` - Chat UI framework
- `werkzeug` - Password hashing
- `requests` - HTTP client

### Kiểm Tra Cài Đặt

```powershell
# Kiểm tra FastAPI
python -c "import fastapi; print(fastapi.__version__)"

# Kiểm tra Chainlit
chainlit --version

# Kiểm tra LangChain
python -c "import langchain; print(langchain.__version__)"
```

---

## 🗄️ Bước 3: Cấu Hình PostgreSQL (Optional nhưng Khuyến Nghị)

### 3.1. Cài Đặt PostgreSQL

**Windows:**
- Download từ: https://www.postgresql.org/download/windows/
- Chạy installer và ghi nhớ password của user `postgres`

**Kiểm tra:**
```powershell
psql --version
```

### 3.2. Cài Đặt pgvector Extension

```powershell
# Kết nối PostgreSQL
psql -U postgres

# Trong psql:
CREATE DATABASE ai_assistant;
\c ai_assistant
CREATE EXTENSION vector;

# Kiểm tra
SELECT * FROM pg_extension WHERE extname = 'vector';

# Thoát
\q
```

### 3.3. Cấu Hình Connection String

Thêm vào file `.env`:
```env
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/ai_assistant
```

---

## 🔑 Bước 4: Cấu Hình Environment Variables

### 4.1. Tạo File .env

```powershell
# Copy file mẫu
copy env.example .env

# Hoặc tạo mới
New-Item -Path .env -ItemType File
```

### 4.2. Điền Thông Tin Vào .env

Mở file `.env` và điền các giá trị:

```env
# ========================================
# OpenAI Configuration (BẮT BUỘC!)
# ========================================
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# ========================================
# API Server Configuration
# ========================================
API_BASE_URL=http://localhost:8000

# ========================================
# PostgreSQL Configuration
# ========================================
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/ai_assistant

# ========================================
# Encoding (Quan trọng cho tiếng Việt!)
# ========================================
PYTHONIOENCODING=utf-8
```

### 4.3. Lấy OpenAI API Key

1. Truy cập: https://platform.openai.com/api-keys
2. Đăng nhập hoặc đăng ký
3. Tạo API key mới
4. Copy key và dán vào file `.env`

⚠️ **Quan trọng**: Giữ API key bí mật, không commit lên Git!

---

## 🏃 Bước 5: Chạy Ứng Dụng

### Option A: Chạy Tự Động Cả 2 Servers (Khuyến Nghị)

```powershell
.\start_both_servers.ps1
```

Script sẽ:
1. Mở terminal mới cho API server (port 8000)
2. Đợi 5 giây
3. Mở terminal mới cho UI server (port 8001)

### Option B: Chạy Thủ Công

#### Terminal 1 - API Server:
```powershell
.\start_api_server.ps1

# Hoặc chạy trực tiếp:
python api_server.py
```

**Output mong đợi:**
```
=========================================================
🚀 Starting AI Assistant API Server
=========================================================
📍 Server: http://localhost:8000
📚 Docs: http://localhost:8000/docs
=========================================================

🔧 Initializing BGE-M3 embeddings...
✅ BGE-M3 embeddings ready
🔧 Initializing OpenAI LLM...
✅ OpenAI LLM ready
🚀 Starting API Server...
✅ API Server ready!
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000
```

#### Terminal 2 - UI Server:
```powershell
.\start_ui_server.ps1

# Hoặc chạy trực tiếp:
chainlit run ui_chainlit.py --port 8001
```

**Output mong đợi:**
```
=========================================================
🎨 Starting Chainlit UI (Frontend)
=========================================================
📍 UI will run on: http://localhost:8001
⚠️  Make sure API server is running on port 8000!
=========================================================

Your app is available at http://localhost:8001
```

---

## 🌐 Bước 6: Truy Cập Ứng Dụng

### 6.1. Mở Trình Duyệt

Truy cập: **http://localhost:8001**

### 6.2. Đăng Nhập

**Default credentials** (nếu có user trong database):
- Email: `admin@example.com`
- Password: `admin123`

⚠️ **Nếu chưa có user**, cần tạo user trong database trước:

```powershell
# Chạy script tạo user (nếu có)
python create_user.py

# Hoặc tạo thủ công trong SQLite
sqlite3 user_data/users.sqlite
```

### 6.3. Kiểm Tra Các Endpoints

- **UI**: http://localhost:8001
- **API**: http://localhost:8000
- **API Health**: http://localhost:8000/health
- **API Docs**: http://localhost:8000/docs (Swagger UI)

---

## 🧪 Bước 7: Chạy Tests

### Test API Server

```powershell
# Đảm bảo API server đang chạy
python test_api_streaming.py
```

**Output mong đợi:**
```
╔══════════════════════════════════════════════════════════╗
║               🧪 API SERVER TEST SUITE                   ║
╚══════════════════════════════════════════════════════════╝

=============================================================
🏥 Testing Health Endpoint
=============================================================
✅ Health check passed!

=============================================================
📝 Testing Non-Streaming Mode
=============================================================
✅ Response received in 2.34s

=============================================================
🌊 Testing Streaming Mode
=============================================================
✅ Streaming completed in 3.12s

=============================================================
📊 TEST SUMMARY
=============================================================
✅ Health Check
✅ Non-Streaming Mode
✅ Streaming Mode
✅ Session Management
✅ Tool Execution
-------------------------------------------------------------
Result: 5/5 tests passed
🎉 All tests passed!
```

### Test UI-API Connection

```powershell
python test_ui_connection.py
```

---

## ❗ Troubleshooting

### Lỗi 1: "Module not found"

**Nguyên nhân**: Chưa cài đặt dependencies

**Giải pháp**:
```powershell
pip install -r requirements_api.txt
pip install -r requirements_ui.txt
```

### Lỗi 2: "Connection refused" khi gọi API

**Nguyên nhân**: API server chưa chạy

**Giải pháp**:
```powershell
# Kiểm tra API server
curl http://localhost:8000/health

# Nếu không có response, chạy API server
python api_server.py
```

### Lỗi 3: "OpenAI API key not found"

**Nguyên nhân**: Chưa set `OPENAI_API_KEY` trong `.env`

**Giải pháp**:
1. Mở file `.env`
2. Thêm dòng: `OPENAI_API_KEY=sk-your-key-here`
3. Restart API server

### Lỗi 4: Font tiếng Việt bị lỗi

**Nguyên nhân**: Encoding issue

**Giải pháp**:
```powershell
# Thêm vào .env
PYTHONIOENCODING=utf-8

# Hoặc chạy scripts .ps1 (đã tự động set UTF-8)
.\start_both_servers.ps1
```

### Lỗi 5: PostgreSQL connection failed

**Nguyên nhân**: PostgreSQL chưa chạy hoặc connection string sai

**Giải pháp**:
```powershell
# Kiểm tra PostgreSQL đang chạy
psql -U postgres -c "SELECT version();"

# Kiểm tra connection string trong .env
DATABASE_URL=postgresql://postgres:PASSWORD@localhost:5432/ai_assistant

# Kiểm tra pgvector extension
psql -U postgres -d ai_assistant -c "SELECT * FROM pg_extension WHERE extname = 'vector';"
```

### Lỗi 6: "Port already in use"

**Nguyên nhân**: Port 8000 hoặc 8001 đã bị chiếm

**Giải pháp**:
```powershell
# Tìm process đang dùng port
netstat -ano | findstr :8000
netstat -ano | findstr :8001

# Kill process (thay PID bằng số thực tế)
taskkill /PID <PID> /F

# Hoặc đổi port
chainlit run ui_chainlit.py --port 8002
```

### Lỗi 7: "torch" installation failed

**Nguyên nhân**: torch requires specific installation method

**Giải pháp**:
```powershell
# Cài torch riêng trước (CPU version)
pip install torch torchvision torchaudio

# Sau đó cài các package khác
pip install -r requirements_api.txt
```

### Lỗi 8: Permission denied khi chạy script .ps1

**Nguyên nhân**: PowerShell execution policy

**Giải pháp**:
```powershell
# Cho phép chạy scripts (chỉ session hiện tại)
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process

# Sau đó chạy script
.\start_both_servers.ps1
```

---

## 🔧 Advanced Configuration

### Thay Đổi Port

#### API Server:
Sửa trong `api_server.py` (dòng cuối):
```python
uvicorn.run(
    "api_server:app",
    host="0.0.0.0",
    port=8000,  # ← Đổi port ở đây
    reload=True,
    log_level="info"
)
```

#### UI Server:
```powershell
chainlit run ui_chainlit.py --port YOUR_PORT
```

Nhớ update `API_BASE_URL` trong `.env` nếu đổi API port.

### Enable Debug Mode

Thêm vào `.env`:
```env
DEBUG=true
LOG_LEVEL=DEBUG
```

### Configure LLM Model

Sửa trong `api_server.py`:
```python
llm_logic = ChatOpenAI(
    model="gpt-4",  # Đổi model ở đây
    temperature=0,
    api_key=OPENAI_API_KEY,
    streaming=True
)
```

Models có thể dùng:
- `gpt-4` - Mạnh nhất, đắt nhất
- `gpt-4-1106-preview` - GPT-4 Turbo
- `gpt-3.5-turbo` - Rẻ, nhanh
- `gpt-3.5-turbo-16k` - Context dài hơn

---

## 📚 Next Steps

Sau khi cài đặt thành công:

1. ✅ Đọc `QUICK_START_REFACTOR.md` - Hướng dẫn nhanh
2. ✅ Đọc `REFACTOR_README.md` - Chi tiết architecture
3. ✅ Đọc `REFACTOR_SUMMARY.md` - Tổng quan refactoring
4. ✅ Test API với `test_api_streaming.py`
5. ✅ Test UI-API với `test_ui_connection.py`
6. ✅ Thử chat tại http://localhost:8001
7. ✅ Xem API docs tại http://localhost:8000/docs

---

## 🆘 Support

Nếu gặp vấn đề:

1. Kiểm tra logs trong terminal
2. Kiểm tra file `.env` đã đúng chưa
3. Chạy test scripts để identify vấn đề
4. Xem phần Troubleshooting ở trên
5. Check API docs: http://localhost:8000/docs

---

**✅ Installation Complete!**

Giờ bạn đã sẵn sàng sử dụng ứng dụng!

🎉 **Happy Coding!**

