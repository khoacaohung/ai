# API Ghi Chú - Hướng Dẫn Sử Dụng

## Tổng Quan

API endpoint cho phép nhận ghi chú từ bên ngoài, tự động phân loại và lưu trữ vào hệ thống.

**Endpoint:** `POST /api/notes/create`  
**Base URL:** `http://localhost:8001` (hoặc URL production của bạn)

---

## Tính Năng

✅ **Tự động phân loại ghi chú** bằng AI (GPT-4)  
✅ **Phân loại thủ công** nếu cần  
✅ **Hỗ trợ ghi chú riêng** (per user) hoặc **ghi chú chung** (shared)  
✅ **Lưu trữ vào PostgreSQL + pgvector** với khả năng tìm kiếm semantic  
✅ **Metadata đầy đủ** (timestamp, user_id, fact_key, fact_label)

---

## Request Schema

### Body (JSON)

```json
{
  "content": "string",        // Nội dung ghi chú (BẮT BUỘC)
  "user_email": "string",     // Email người tạo (BẮT BUỘC)
  "is_shared": boolean,       // true = chung, false = riêng (mặc định: false)
  "auto_classify": boolean,   // true = tự động phân loại (mặc định: true)
  "fact_key": "string",       // Khóa phân loại thủ công (tùy chọn)
  "fact_label": "string"      // Nhãn phân loại thủ công (tùy chọn)
}
```

### Các Tham Số

| Tham số | Type | Bắt buộc | Mô tả |
|---------|------|----------|-------|
| `content` | string | ✅ | Nội dung ghi chú (min 1 ký tự) |
| `user_email` | string | ✅ | Email người tạo ghi chú |
| `is_shared` | boolean | ❌ | `false` = ghi chú riêng, `true` = ghi chú chung (default: `false`) |
| `auto_classify` | boolean | ❌ | `true` = tự động phân loại bằng AI (default: `true`) |
| `fact_key` | string | ❌ | Khóa phân loại thủ công (nếu `auto_classify=false`) |
| `fact_label` | string | ❌ | Nhãn phân loại thủ công (nếu `auto_classify=false`) |

---

## Response Schema

### Success Response (HTTP 200)

```json
{
  "success": true,
  "note_id": "uuid-string",
  "fact_key": "string",
  "fact_label": "string",
  "message": "✅ Đã lưu ghi chú thành công vào 'Công Việc'"
}
```

### Error Response (HTTP 200 với success=false)

```json
{
  "success": false,
  "note_id": null,
  "fact_key": "general",
  "fact_label": "General",
  "message": "❌ Lỗi: <mô tả lỗi>"
}
```

---

## Ví Dụ Sử Dụng

### 1. Tạo Ghi Chú Với Phân Loại Tự Động

**Request:**
```bash
curl -X POST http://localhost:8001/api/notes/create \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Nhớ mua sữa tươi cho bé vào chiều nay",
    "user_email": "user@example.com",
    "is_shared": false,
    "auto_classify": true
  }'
```

**Response:**
```json
{
  "success": true,
  "note_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "fact_key": "gia_dinh",
  "fact_label": "Gia Đình",
  "message": "✅ Đã lưu ghi chú thành công vào 'Gia Đình'"
}
```

**Giải thích:**
- AI phân tích nội dung "mua sữa cho bé" → phân loại vào `gia_dinh` (Gia Đình)
- Ghi chú được lưu riêng cho `user@example.com`

---

### 2. Tạo Ghi Chú Với Phân Loại Thủ Công

**Request:**
```bash
curl -X POST http://localhost:8001/api/notes/create \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Họp team vào 14h00 ngày mai",
    "user_email": "user@example.com",
    "is_shared": false,
    "auto_classify": false,
    "fact_key": "cong_viec",
    "fact_label": "Công Việc"
  }'
```

**Response:**
```json
{
  "success": true,
  "note_id": "a1b2c3d4-e5f6-7890-abcd-1234567890ab",
  "fact_key": "cong_viec",
  "fact_label": "Công Việc",
  "message": "✅ Đã lưu ghi chú thành công vào 'Công Việc'"
}
```

**Giải thích:**
- Không dùng AI phân loại
- Người dùng tự chỉ định `fact_key` và `fact_label`

---

### 3. Tạo Ghi Chú Dùng Chung (Shared)

**Request:**
```bash
curl -X POST http://localhost:8001/api/notes/create \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Thông báo: Văn phòng đóng cửa ngày 15/12",
    "user_email": "admin@example.com",
    "is_shared": true,
    "auto_classify": true
  }'
```

**Response:**
```json
{
  "success": true,
  "note_id": "b2c3d4e5-f6a7-8901-bcde-234567890abc",
  "fact_key": "thong_bao",
  "fact_label": "Thông Báo",
  "message": "✅ Đã lưu ghi chú thành công vào 'Thông Báo'"
}
```

**Giải thích:**
- `is_shared=true` → tất cả user có thể tìm thấy ghi chú này
- Metadata có `user_id = "SHARED"`

---

## Cách Phân Loại Hoạt Động

### Phân Loại Tự Động (auto_classify=true)

1. **Tải fact_map của user**: Hệ thống tải danh sách các danh mục đã có của user
2. **Gọi GPT-4**: Phân tích nội dung ghi chú, so sánh với danh mục hiện tại
3. **Quyết định**:
   - Nếu khớp với danh mục có sẵn → **TÁI SỬ DỤNG** (ví dụ: "xem ảnh phan thiet" → `du_lich`)
   - Nếu không khớp → **TẠO MỚI** (ví dụ: "pass server của tôi" → `server_thong_tin`)
4. **Lưu vào fact_map**: Danh mục mới được lưu lại để lần sau tái sử dụng

### Phân Loại Thủ Công (auto_classify=false)

- Người dùng cung cấp `fact_key` và `fact_label` trực tiếp
- Không gọi AI
- Phù hợp khi biết chính xác danh mục

---

## Tích Hợp Vào Ứng Dụng

### Python Example

```python
import requests

def create_note(content, user_email, is_shared=False):
    url = "http://localhost:8001/api/notes/create"
    payload = {
        "content": content,
        "user_email": user_email,
        "is_shared": is_shared,
        "auto_classify": True
    }
    
    response = requests.post(url, json=payload)
    if response.status_code == 200:
        data = response.json()
        if data["success"]:
            print(f"✅ Đã lưu: {data['note_id']}")
            print(f"   Phân loại: {data['fact_label']}")
        else:
            print(f"❌ Lỗi: {data['message']}")
    else:
        print(f"❌ HTTP Error: {response.status_code}")

# Sử dụng
create_note("Nhớ gọi điện cho khách hàng A", "sales@company.com")
```

### JavaScript (Fetch API)

```javascript
async function createNote(content, userEmail, isShared = false) {
  const response = await fetch('http://localhost:8001/api/notes/create', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      content: content,
      user_email: userEmail,
      is_shared: isShared,
      auto_classify: true
    })
  });
  
  const data = await response.json();
  if (data.success) {
    console.log(`✅ Đã lưu: ${data.note_id}`);
    console.log(`   Phân loại: ${data.fact_label}`);
  } else {
    console.error(`❌ Lỗi: ${data.message}`);
  }
}

// Sử dụng
createNote("Nhớ gọi điện cho khách hàng A", "sales@company.com");
```

---

## Testing

### Chạy Test Script

```bash
python test_note_api.py
```

Script này sẽ test:
- Health check API
- Tạo ghi chú với phân loại tự động
- Tạo ghi chú với phân loại thủ công
- Tạo ghi chú dùng chung

---

## Lưu Ý Quan Trọng

### 1. API Server Phải Đang Chạy

```bash
# Chạy API server
python api_server.py

# Hoặc dùng uvicorn
uvicorn api_server:app --host 0.0.0.0 --port 8001 --reload
```

### 2. PostgreSQL + pgvector

- Đảm bảo PostgreSQL đã cài đặt extension `pgvector`
- Connection string đúng trong `.env`:
  ```
  POSTGRES_CONNECTION_STRING=postgresql://user:password@localhost:5432/dbname
  ```

### 3. OpenAI API Key

- Cần `OPENAI_API_KEY` trong `.env` cho tự động phân loại
- Không cần nếu chỉ dùng `auto_classify=false`

### 4. Encoding UTF-8

- API đã được cấu hình xử lý UTF-8 đúng cách
- Hỗ trợ tiếng Việt có dấu

---

## Xem Lại Ghi Chú

Sau khi lưu, ghi chú có thể được tìm kiếm thông qua:

1. **Chat Interface** (app.py / app_notes.py):
   - "xem ghi chú về..."
   - "tìm ghi chú công việc"

2. **Vector Search** (semantic search):
   - Hệ thống dùng BGE-M3 embeddings
   - Tìm kiếm theo ngữ nghĩa, không chỉ từ khóa

3. **Filter theo fact_key**:
   - Lọc theo danh mục đã phân loại
   - Ví dụ: Chỉ xem ghi chú về "Công Việc"

---

## Support

Nếu gặp vấn đề:

1. Kiểm tra logs của API server
2. Kiểm tra PostgreSQL connection
3. Xem `.env` file có đầy đủ config không
4. Chạy `python check_env.py` để kiểm tra môi trường

---

## License

MIT License - Xem LICENSE file để biết thêm chi tiết
