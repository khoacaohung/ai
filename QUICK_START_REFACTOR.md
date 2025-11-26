# 🚀 Quick Start - Kiến Trúc Client-Server Mới

## 📋 Tóm Tắt

Ứng dụng đã được refactor thành **2 server riêng biệt**:

```
┌─────────────────────┐         ┌──────────────────────┐
│   UI Server         │  HTTP   │   API Server         │
│   (Chainlit)        │ ◄─────► │   (FastAPI)          │
│   Port 8001         │  SSE    │   Port 8000          │
└─────────────────────┘         └──────────────────────┘
         ▲                                ▲
         │                                │
    [Browser]                      [AI Logic/Tools]
```

## ⚡ Cài Đặt Nhanh (3 Bước)

### 1️⃣ Cài Dependencies

```powershell
# Tất cả dependencies (API + UI)
pip install -r requirements_api.txt
pip install -r requirements_ui.txt
```

### 2️⃣ Cấu Hình .env

```env
OPENAI_API_KEY=your-key-here
API_BASE_URL=http://localhost:8000
```

### 3️⃣ Chạy 2 Servers

**Cách 1: Tự động (Khuyên dùng)**
```powershell
.\start_both_servers.ps1
```

**Cách 2: Thủ công (2 terminal riêng)**
```powershell
# Terminal 1 - API Backend
.\start_api_server.ps1

# Terminal 2 - UI Frontend  
.\start_ui_server.ps1
```

## 🌐 Truy Cập

- **UI**: http://localhost:8001
- **API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

## 🧪 Test

```powershell
# Test API server
python test_api_streaming.py

# Test UI-API connection
python test_ui_connection.py
```

## 📁 Files Mới

| File | Mô tả |
|------|-------|
| `api_server.py` | Backend FastAPI (Logic AI) |
| `ui_chainlit.py` | Frontend Chainlit (UI thuần) |
| `requirements_api.txt` | Dependencies cho API |
| `requirements_ui.txt` | Dependencies cho UI |
| `start_both_servers.ps1` | Script chạy cả 2 servers |
| `test_api_streaming.py` | Test API functionality |
| `REFACTOR_README.md` | Hướng dẫn chi tiết |

## 🔧 API Usage

### Streaming (cho Chainlit):
```python
POST http://localhost:8000/chat
{
  "message": "Hello",
  "session_id": "abc123",
  "user_email": "user@example.com",
  "stream": true,
  "mode": "AGENT"
}
```
→ Response: **Server-Sent Events (SSE)**

### Non-Streaming (cho Rocket.Chat/Mattermost):
```python
POST http://localhost:8000/chat
{
  "message": "Hello",
  "session_id": "abc123",
  "user_email": "user@example.com",
  "stream": false,
  "mode": "AGENT"
}
```
→ Response: **JSON** `{"response": "..."}`

## ✨ Tính Năng Mới

- ✅ **Dual Mode**: Streaming + Non-streaming
- ✅ **Multi-User**: Session riêng biệt cho mỗi user
- ✅ **Tách Logic**: Backend hoàn toàn độc lập với UI
- ✅ **Dễ Tích Hợp**: REST API chuẩn, sẵn sàng cho Rocket.Chat/Mattermost

## 🆘 Troubleshooting

**Lỗi: Connection refused**
```powershell
# Đảm bảo API server đang chạy
curl http://localhost:8000/health
```

**Lỗi: Module not found**
```powershell
pip install -r requirements_api.txt
pip install -r requirements_ui.txt
```

**Font tiếng Việt bị lỗi**
```powershell
# Scripts .ps1 đã tự động set UTF-8
# Nếu vẫn lỗi, thêm vào .env:
PYTHONIOENCODING=utf-8
```

## 📚 Đọc Thêm

- Chi tiết architecture: `REFACTOR_README.md`
- Tích hợp với platform khác: `REFACTOR_README.md` → "Tích Hợp"
- API documentation: http://localhost:8000/docs (khi server chạy)

---

**Happy Coding! 🎉**

