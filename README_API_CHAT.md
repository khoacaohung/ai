# 🚀 API CHAT ENDPOINT - FULL LOGIC WITHOUT CHAINLIT UI

## Tổng Quan

**VẤN ĐỀ TRƯỚC ĐÂY:**
- API bên ngoài chỉ có thể gửi message vào `PENDING_MESSAGES`
- Phải đợi user mở Chainlit UI để xử lý
- KHÔNG thể chạy full logic (agent, tools, RAG) trực tiếp

**GIẢI PHÁP MỚI:**
- Tách core logic ra khỏi Chainlit thành module độc lập: `core_logic.py`
- API endpoint `/api/chat` chạy FULL logic ngay lập tức
- Trả kết quả đầy đủ mà KHÔNG cần Chainlit UI

---

## Kiến Trúc Mới

```
┌─────────────────────────────────────────────────────────────────┐
│                        EXTERNAL API CALL                        │
│                  POST /api/chat (port 8001)                     │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                       api_server.py                             │
│                    (Flask endpoint)                             │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                       core_logic.py                             │
│                  (CoreLogicEngine class)                        │
│                                                                 │
│  • Độc lập khỏi Chainlit                                        │
│  • Khởi tạo Agent + Tools                                       │
│  • Xử lý RAG, LLM, Database                                     │
│  • Trả kết quả đầy đủ                                           │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                     BUSINESS LOGIC MODULES                      │
│                                                                 │
│  task_manager.py  │  note_manager.py  │  file_manager.py       │
│  ocrm_api.py      │  reminder_manager.py                       │
│  postgres_utils.py (PGVector + PostgreSQL)                     │
└─────────────────────────────────────────────────────────────────┘
```

---

## Cách Sử Dụng

### 1️⃣ Start API Server

```bash
# Terminal 1: Start API server
python api_server.py
```

Output:
```
🚀 API Server đang chạy trên http://localhost:8001
   - 🚀 CHAT (FULL LOGIC): POST /api/chat
   ...
✅ [API] Server khởi động trên port 8001
```

### 2️⃣ Gọi API từ bên ngoài

#### **Python Example:**

```python
import requests

# Request
response = requests.post(
    "http://localhost:8001/api/chat",
    json={
        "user_email": "user@example.com",
        "message": "tôi thích ăn gì?",
        "user_name": "Nguyễn Văn A",  # optional
        "is_admin": False,  # optional
        "mode": "AGENT"  # optional: "AGENT" hoặc "SELL"
    }
)

# Response
result = response.json()
print(result["response"])  # Câu trả lời từ agent
```

#### **cURL Example:**

```bash
curl -X POST http://localhost:8001/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "user_email": "user@example.com",
    "message": "xem danh sách công việc"
  }'
```

#### **JavaScript Example:**

```javascript
const response = await fetch('http://localhost:8001/api/chat', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    user_email: 'user@example.com',
    message: 'tạo task họp team ngày mai 10h'
  })
});

const result = await response.json();
console.log(result.response);
```

### 3️⃣ Test với Script Demo

```bash
# Chạy file test có sẵn
python test_api_chat.py
```

---

## API Specification

### **Endpoint:** `POST /api/chat`

### **Request Body:**

```json
{
  "user_email": "user@example.com",      // Bắt buộc
  "message": "tôi thích ăn gì?",         // Bắt buộc
  "user_name": "Nguyễn Văn A",           // Optional
  "is_admin": false,                     // Optional (default: false)
  "mode": "AGENT"                        // Optional: "AGENT" | "SELL" (default: "AGENT")
}
```

### **Response (Success):**

```json
{
  "success": true,
  "response": "Bạn thích ăn phở bò và bún chả",
  "intermediate_steps": [
    "AgentAction(tool='hoi_thong_tin', tool_input={'cau_hoi': 'tôi thích ăn gì?'}, ...)"
  ],
  "tool_used": "hoi_thong_tin",
  "user_email": "user@example.com",
  "timestamp": "2024-01-20T10:30:00+07:00"
}
```

### **Response (Error):**

```json
{
  "success": false,
  "error": "Missing user_email",
  "error_detail": "Traceback..."
}
```

---

## Các Tools Được Hỗ Trợ

Hiện tại `core_logic.py` hỗ trợ các tools cơ bản:

| Tool | Mô tả | Ví dụ |
|------|-------|-------|
| `hoi_thong_tin` | Tìm kiếm trong bộ nhớ RAG | "tôi thích ăn gì?" |
| `luu_thong_tin` | Lưu thông tin mới | "lưu rằng tôi thích phở" |
| `xem_danh_sach_cong_viec` | Xem tasks | "xem công việc của tôi" |
| `tao_cong_viec` | Tạo task mới | "tạo task họp team ngày mai" |
| `danh_dau_hoan_thanh` | Complete task | "hoàn thành task #123" |
| `tim_kiem_san_pham` | Tìm sản phẩm OCRM | "tìm máy cắt cỏ" |

**Lưu ý:** Đây là **simplified version**. Để thêm full tools (30+ tools) từ `app.py`, xem phần "Mở Rộng" bên dưới.

---

## So Sánh: Trước vs Sau

### **TRƯỚC (Old Flow):**

```
External API → api_server.py → PENDING_MESSAGES (lưu tạm)
                                      ↓
                              User mở Chainlit UI
                                      ↓
                              app.py on_message xử lý
                                      ↓
                              Trả kết quả trong UI
```

❌ **Vấn đề:**
- Phải đợi user mở UI
- Không thể dùng programmatically
- Không có response ngay lập tức

### **SAU (New Flow):**

```
External API → api_server.py /api/chat → core_logic.py
                                              ↓
                                    Agent xử lý FULL logic
                                              ↓
                                    Trả JSON response ngay
```

✅ **Ưu điểm:**
- Response ngay lập tức
- Không cần Chainlit UI
- Có thể tích hợp với bất kỳ hệ thống nào (mobile app, chatbot, automation)

---

## Mở Rộng

### Thêm Tools Mới vào `core_logic.py`

1. Mở file `core_logic.py`
2. Tìm method `_build_agent()`
3. Thêm tool mới:

```python
@tool
async def tool_moi(param: str):
    """Mô tả tool"""
    # Logic xử lý
    return "Kết quả"

# Thêm vào tools list
tools = [
    hoi_thong_tin,
    luu_thong_tin,
    tool_moi,  # ← Thêm ở đây
    ...
]
```

### Sync Tools từ `app.py`

Nếu muốn đồng bộ TOÀN BỘ tools từ `app.py`:

1. Copy tools từ `setup_chat_session()` trong `app.py`
2. Paste vào `_build_agent()` trong `core_logic.py`
3. Xử lý UI dependencies:
   - Replace `cl.Message` → return string
   - Replace `cl.Action` → return data
   - Replace `cl.CustomElement` → return JSON

---

## Production Checklist

- [ ] **Authentication**: Thêm API key/JWT authentication
- [ ] **Rate Limiting**: Giới hạn request/user
- [ ] **Logging**: Log tất cả requests
- [ ] **Error Handling**: Handle gracefully
- [ ] **Caching**: Cache results cho frequent queries
- [ ] **Monitoring**: Setup metrics (response time, success rate)
- [ ] **Database Pool**: Optimize PostgreSQL connections
- [ ] **Async Workers**: Use Celery/Redis queue cho heavy tasks

---

## Troubleshooting

### ❌ "Connection refused" khi gọi API

**Nguyên nhân:** API server chưa chạy

**Giải pháp:**
```bash
python api_server.py
```

### ❌ "Missing user_email"

**Nguyên nhân:** Request body thiếu `user_email`

**Giải pháp:** Kiểm tra JSON payload

### ❌ "Error initializing vectorstore"

**Nguyên nhân:** PostgreSQL chưa chạy hoặc connection string sai

**Giải pháp:**
```bash
# Check PostgreSQL
psql -U postgres -c "\l"

# Check .env
cat .env | grep POSTGRES
```

### ❌ Response chậm (>5s)

**Nguyên nhân:** Agent chạy nhiều tools

**Giải pháp:**
- Optimize prompt để agent chọn tool đúng ngay lần đầu
- Tăng `max_iterations` nếu cần
- Cache kết quả frequent queries

---

## FAQ

**Q: Chainlit UI vẫn hoạt động bình thường không?**  
A: Có. `app.py` vẫn hoạt động độc lập. `core_logic.py` là module song song.

**Q: Có thể gọi đồng thời từ cả API và Chainlit UI không?**  
A: Có. Mỗi request độc lập, share chung vectorstore/database.

**Q: Performance có bị ảnh hưởng không?**  
A: Không. Core logic đã được optimize. Có thể cải thiện thêm bằng caching.

**Q: Có thể deploy riêng api_server.py không?**  
A: Có. Deploy `api_server.py` + `core_logic.py` + các modules business logic.

---

## Contact

Nếu có vấn đề, tạo issue hoặc liên hệ team.

---

**Version:** 1.0  
**Last Updated:** 2024-11-20  
**Author:** AI Assistant
