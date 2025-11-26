# 🔗 HƯỚNG DẪN TÍCH HỢP STREAMING

## 📋 Tổng quan

Hệ thống đã được tách thành 2 phần:

### 1. **API Server** (`api_server.py`) - Backend
- Xử lý toàn bộ logic AI/Database/RAG
- Hỗ trợ **Streaming** (Server-Sent Events)
- Chạy trên port **8001** (mặc định)

### 2. **Chainlit Frontend** (`app.py`) - Frontend Client
- Chỉ có giao diện Chainlit
- Gọi API và hiển thị streaming response
- Hiệu ứng chữ chạy mượt mà (typing effect)

---

## 🚀 CÁCH CHẠY

### Bước 1: Kiểm tra file .env
```env
# Thêm dòng này vào file .env (nếu chưa có)
API_SERVER_URL=http://localhost:8001
API_SERVER_PORT=8001
```

### Bước 2: Khởi động API Server (Terminal 1)
```bash
# Mở terminal đầu tiên
python api_server.py
```

**Kết quả mong đợi:**
```
🚀 API Server đang chạy trên http://localhost:8001
   - DELETE FILE: POST /api/delete-file
   - EDIT FILE:   POST /api/edit-file
   - 🚀 CHAT (FULL LOGIC): POST /api/chat
✅ [API] Server khởi động trên port 8001
```

### Bước 3: Khởi động Chainlit Frontend (Terminal 2)
```bash
# Mở terminal thứ hai
chainlit run app.py
```

**Kết quả mong đợi:**
```
🎨 CHAINLIT FRONTEND CLIENT
📡 API Server: http://localhost:8001
🌐 Chat Endpoint: http://localhost:8001/api/chat
ℹ️  Lưu ý: Đảm bảo API Server (api_server.py) đang chạy!
```

---

## ✨ TÍNH NĂNG ĐÃ CẬP NHẬT

### 1. **API Server** (`api_server.py`)

#### Endpoint `/api/chat` hỗ trợ 2 chế độ:

**A. Non-Streaming Mode** (`stream=false` - Cho Rocket.Chat)
```python
# Request
{
    "user_email": "user@example.com",
    "message": "tôi thích ăn gì?",
    "stream": false
}

# Response (JSON đầy đủ)
{
    "success": true,
    "response": "Câu trả lời đầy đủ từ agent",
    "intermediate_steps": [...],
    "tool_used": "hoi_thong_tin",
    "timestamp": "2024-01-20T10:30:00+07:00"
}
```

**B. Streaming Mode** (`stream=true` - Cho Chainlit)
```python
# Request
{
    "user_email": "user@example.com",
    "message": "tôi thích ăn gì?",
    "stream": true
}

# Response (Server-Sent Events)
data: {"type": "token", "content": "Bạn"}
data: {"type": "token", "content": " thích"}
data: {"type": "token", "content": " ăn"}
data: {"type": "token", "content": " phở"}
data: {"type": "done", "full_response": "Bạn thích ăn phở"}
```

### 2. **Chainlit Frontend** (`app.py`)

#### Tính năng chính:
✅ **Streaming Response** - Hiển thị chữ chạy từng từ (typing effect)  
✅ **Error Handling** - Xử lý timeout, connection error  
✅ **Chat Profiles** - Hỗ trợ AGENT/SELL mode  
✅ **Clean Code** - Không còn logic AI/Database phức tạp

---

## 🧪 KIỂM TRA

### Test 1: Streaming Response
1. Khởi động cả 2 server
2. Mở trình duyệt: `http://localhost:8000`
3. Đăng nhập với email/password bất kỳ
4. Gửi câu hỏi: "tôi thích ăn gì?"
5. **Kỳ vọng**: Thấy chữ chạy từng từ (không phải hiện toàn bộ 1 lúc)

### Test 2: Non-Streaming (Cho Rocket.Chat sau này)
```bash
# Test bằng curl
curl -X POST http://localhost:8001/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "user_email": "test@example.com",
    "message": "hello",
    "stream": false
  }'
```

**Kỳ vọng**: Nhận được JSON response đầy đủ

---

## 🔧 CẤU TRÚC CODE

### API Server (`api_server.py`)
```python
@app.route('/api/chat', methods=['POST', 'OPTIONS'])
def chat():
    # 1. Lấy tham số từ request
    stream = data.get('stream', False)
    
    # 2. Xử lý logic (core_logic.process_message_for_user)
    result = process_message(...)
    
    # 3. Trả về theo định dạng
    if stream:
        return StreamingResponse(generate(), mimetype='text/event-stream')
    else:
        return jsonify(result)
```

### Chainlit Frontend (`app.py`)
```python
@cl.on_message
async def on_message(message):
    # 1. Chuẩn bị payload
    payload = {"user_email": ..., "message": ..., "stream": True}
    
    # 2. Gọi API với httpx streaming
    async with client.stream('POST', API_CHAT_ENDPOINT, json=payload) as response:
        # 3. Xử lý Server-Sent Events
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                data = json.loads(line[6:])
                
                if data["type"] == "token":
                    # Hiển thị từng token
                    await response_msg.stream_token(data["content"])
                
                elif data["type"] == "done":
                    # Kết thúc
                    break
```

---

## 🐛 XỬ LÝ LỖI

### Lỗi: "Không thể kết nối tới API Server"

**Nguyên nhân**: API Server chưa chạy hoặc sai port

**Giải pháp**:
1. Kiểm tra API Server đang chạy: `http://localhost:8001/health`
2. Kiểm tra port trong `.env`
3. Kiểm tra firewall

### Lỗi: "Timeout khi kết nối"

**Nguyên nhân**: Request xử lý quá lâu

**Giải pháp**:
- Tăng timeout trong `app.py`: `httpx.AsyncClient(timeout=300.0)`
- Kiểm tra performance API Server

### Lỗi: "JSON decode error"

**Nguyên nhân**: Server trả về dữ liệu không đúng format

**Giải pháp**:
- Kiểm tra log của API Server
- Đảm bảo `core_logic.process_message_for_user()` trả về đúng format

---

## 📊 LOGS

### API Server
```
[API Chat] Processing message for user@example.com: tôi thích ăn gì? (stream=True)
[API Chat] Starting stream for user@example.com
```

### Chainlit Frontend
```
[Chat] User=user@example.com, Mode=AGENT, Message=tôi thích ăn gì?...
[Chat] Stream completed. Total length: 45
```

---

## 🎯 ĐIỂM KHÁC BIỆT CHÍNH

| Tính năng | Code Cũ | Code Mới |
|-----------|---------|----------|
| **Kiến trúc** | Monolithic (1 file) | Client-Server (2 file) |
| **Logic AI** | Trong `app.py` | Trong `api_server.py` |
| **Streaming** | ❌ Không có | ✅ Server-Sent Events |
| **Tích hợp** | Chỉ Chainlit | Chainlit + Rocket.Chat |
| **Maintainability** | Khó bảo trì | Dễ mở rộng |

---

## 🔮 TƯƠNG LAI: TÍCH HỢP ROCKET.CHAT

Khi cần tích hợp Rocket.Chat, chỉ cần:

1. Gọi API `/api/chat` với `stream=false`
2. Nhận JSON response đầy đủ
3. Hiển thị trong Rocket.Chat

```python
# Ví dụ Rocket.Chat integration
response = requests.post(
    'http://localhost:8001/api/chat',
    json={
        "user_email": "rocketchat_user@example.com",
        "message": user_message,
        "stream": False  # Rocket.Chat không cần streaming
    }
)

result = response.json()
rocket_chat_message = result["response"]
```

---

## 📞 HỖ TRỢ

Nếu gặp vấn đề:
1. Kiểm tra log của cả 2 server
2. Kiểm tra network (firewall, port)
3. Test API bằng curl/Postman trước

---

**Tác giả**: AI Assistant  
**Ngày tạo**: 21/11/2025  
**Phiên bản**: 1.0
