# 🚀 HƯỚNG DẪN NHANH - API CHAT FULL LOGIC

## Bạn cần gì?

Bạn muốn **gọi API từ bên ngoài** (mobile app, web, automation) để chat với AI assistant và nhận kết quả NGAY LẬP TỨC, **KHÔNG cần mở Chainlit UI**.

## Giải pháp đã có sẵn! ✅

### 📁 Files đã tạo:

1. **`core_logic.py`** - Logic xử lý độc lập khỏi Chainlit
2. **`api_server.py`** - Đã thêm endpoint `/api/chat` (dòng 1121-1195)
3. **`test_api_chat.py`** - File test demo
4. **`README_API_CHAT.md`** - Tài liệu đầy đủ

---

## Cách dùng (3 bước)

### Bước 1: Start API Server

```bash
# Terminal 1
python api_server.py
```

Thấy dòng này là OK:
```
✅ [API] Server khởi động trên port 8001
🚀 CHAT (FULL LOGIC): POST /api/chat
```

### Bước 2: Test thử

```bash
# Terminal 2
python test_api_chat.py
```

Sẽ chạy 6 test cases:
- ✅ Test RAG query
- ✅ Test xem task list  
- ✅ Test lưu thông tin
- ✅ Test tạo task
- ✅ Test tìm sản phẩm
- ✅ Test full JSON response

### Bước 3: Gọi từ code của bạn

**Python:**
```python
import requests

response = requests.post(
    "http://localhost:8001/api/chat",
    json={
        "user_email": "onsm@oshima.vn",
        "message": "tôi thích ăn gì?"
    }
)

result = response.json()
print(result["response"])  # Câu trả lời
```

**JavaScript:**
```javascript
const res = await fetch('http://localhost:8001/api/chat', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    user_email: 'onsm@oshima.vn',
    message: 'xem danh sách công việc'
  })
});

const data = await res.json();
console.log(data.response);
```

**cURL:**
```bash
curl -X POST http://localhost:8001/api/chat \
  -H "Content-Type: application/json" \
  -d '{"user_email":"onsm@oshima.vn","message":"tạo task test"}'
```

---

## Request Format

```json
{
  "user_email": "user@example.com",  // BẮT BUỘC
  "message": "câu hỏi của bạn",      // BẮT BUỘC
  "user_name": "Tên",                // Optional
  "is_admin": false,                 // Optional
  "mode": "AGENT"                    // Optional: "AGENT" hoặc "SELL"
}
```

## Response Format

```json
{
  "success": true,
  "response": "Câu trả lời từ AI",
  "tool_used": "hoi_thong_tin",
  "timestamp": "2024-11-20T10:30:00+07:00"
}
```

---

## Tools được hỗ trợ

- 📚 **hoi_thong_tin**: Tìm trong bộ nhớ
- 💾 **luu_thong_tin**: Lưu thông tin
- 📋 **xem_danh_sach_cong_viec**: Xem tasks
- ➕ **tao_cong_viec**: Tạo task mới
- ✅ **danh_dau_hoan_thanh**: Complete task
- 🔍 **tim_kiem_san_pham**: Tìm sản phẩm OCRM

---

## Ví dụ thực tế

### 1. Hỏi thông tin đã lưu
```python
POST /api/chat
{
  "user_email": "onsm@oshima.vn",
  "message": "tôi thích ăn gì?"
}

→ Response: "Bạn thích ăn phở và bún chả"
```

### 2. Tạo task
```python
POST /api/chat
{
  "user_email": "onsm@oshima.vn",
  "message": "tạo task họp team ngày mai 10h, priority cao"
}

→ Response: "✅ Đã tạo công việc #123: Họp team (Hạn: 21/11/2024 10:00)"
```

### 3. Xem tasks
```python
POST /api/chat
{
  "user_email": "onsm@oshima.vn",
  "message": "xem công việc chưa hoàn thành"
}

→ Response: "📋 Danh sách công việc: 5 task(s)\n#123 - Họp team\n..."
```

### 4. Tìm sản phẩm
```python
POST /api/chat
{
  "user_email": "onsm@oshima.vn",
  "message": "tìm máy cắt cỏ",
  "mode": "SELL"
}

→ Response: "🔍 Tìm thấy 3 sản phẩm:\n• Máy cắt cỏ Honda..."
```

---

## So với trước đây

### ❌ TRƯỚC (Old):
```
API → lưu vào PENDING_MESSAGES → đợi user mở UI → xử lý
```
- Phải đợi
- Không có response ngay
- Không dùng được programmatically

### ✅ SAU (New):
```
API → core_logic.py → xử lý ngay → trả JSON response
```
- Ngay lập tức
- Full logic (agent + tools + RAG)
- Dùng được từ bất kỳ đâu

---

## Lưu ý

1. **API server phải chạy trước**: `python api_server.py`
2. **PostgreSQL phải chạy**: Cần cho vectorstore
3. **Chainlit UI vẫn hoạt động bình thường**: Độc lập với API

---

## Next Steps

1. ✅ Test với `test_api_chat.py`
2. ✅ Tích hợp vào mobile app/web của bạn
3. ⚠️ Production: Thêm authentication (API key/JWT)
4. ⚠️ Production: Rate limiting
5. 📖 Đọc chi tiết: `README_API_CHAT.md`

---

## Troubleshooting

**Lỗi "Connection refused":**
```bash
# Start API server
python api_server.py
```

**Lỗi "Missing user_email":**
→ Kiểm tra JSON payload có `user_email` không

**Response chậm:**
→ Bình thường lần đầu (khởi tạo agent), lần sau sẽ nhanh

---

**Có vấn đề?** Xem file `README_API_CHAT.md` để biết thêm chi tiết!
