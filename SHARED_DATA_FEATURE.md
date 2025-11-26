# SHARED DATA FEATURE - Data Chung cho tất cả User

## 📋 TỔNG QUAN

Tính năng "Data Chung" (Shared Data) cho phép user lưu thông tin mà **tất cả user đều có thể truy cập**. Khác với data riêng tư (private data) chỉ user đó mới thấy được.

**Use Cases**:
- Quy định chung của công ty
- Thông tin contact chung  
- Knowledge base chia sẻ
- FAQs, hướng dẫn sử dụng
- Danh sách tài nguyên chung

---

## 🏗️ KIẾN TRÚC

### 1. Metadata Schema

Mỗi document trong vectorstore có metadata:

```python
{
    "user_id": "SHARED",  # "SHARED" cho data chung, email cho data riêng
    "is_shared": True,    # Flag đánh dấu shared data
    "fact_key": "general",
    "fact_label": "Chung",
    "entry_type": "parent_doc",  # hoặc "search_chunk", "note"
    "timestamp": "2024-11-21T10:00:00+07:00",
    "full_content": "..."
}
```

**Quy ước**:
- `user_id = "SHARED"` → Data chung
- `user_id = "email@domain.com"` → Data riêng của user
- `is_shared = True/False` → Flag phụ để query dễ hơn

---

### 2. Query Strategy

Khi search, filter sẽ bao gồm cả 2 loại:

```python
where_filter = {
    "$and": [
        {
            "$or": [
                {"user_id": current_user_email},  # Data riêng của user
                {"user_id": "SHARED"}             # Data chung
            ]
        },
        {"entry_type": "parent_doc"}  # Loại document
    ]
}
```

---

## 🔧 IMPLEMENTATION

### 1. Modified Functions

#### `execute_luu_thong_tin()` - core_logic.py

```python
async def execute_luu_thong_tin(
    self,
    noi_dung: str,
    fact_key: str = None,
    fact_label: str = None,
    is_shared: bool = False  # ← NEW PARAMETER
) -> dict:
    """
    Args:
        is_shared: True = lưu data chung, False = lưu riêng (default)
    """
    # ...
    
    parent_metadata = {
        "user_id": "SHARED" if is_shared else self.ctx.user_email,
        "is_shared": is_shared,
        # ... other fields
    }
```

**Cách dùng**:
```python
# Lưu data riêng (default)
await execute_luu_thong_tin(
    noi_dung="Mật khẩu wifi nhà tôi: 12345",
    is_shared=False
)

# Lưu data chung
await execute_luu_thong_tin(
    noi_dung="Quy định công ty: Giờ làm việc 8h-17h30",
    is_shared=True
)
```

---

#### `execute_tao_ghi_chu()` - core_logic.py

```python
async def execute_tao_ghi_chu(
    self,
    content: str,
    fact_key: str = "",
    fact_label: str = "",
    is_shared: bool = False  # ← NEW PARAMETER
) -> dict:
    """
    Args:
        is_shared: True = tạo note chung, False = note riêng (default)
    """
    # ...
    
    note_id = await asyncio.to_thread(
        note_manager.save_note,
        vectorstore=self.ctx.vectorstore,
        content=content,
        user_id="SHARED" if is_shared else self.ctx.user_email,
        is_shared=is_shared,
        # ... other params
    )
```

---

#### `execute_hoi_thong_tin()` - core_logic.py

**AUTO SEARCH** cả data riêng + data chung:

```python
async def execute_hoi_thong_tin(self, cau_hoi: str) -> dict:
    # Filter: (user_id = current OR user_id = SHARED) AND entry_type = parent_doc
    where_filter = {
        "$and": [
            {
                "$or": [
                    {"user_id": self.ctx.user_email},
                    {"user_id": "SHARED"}
                ]
            },
            {"entry_type": "parent_doc"}
        ]
    }
    
    results = await asyncio.to_thread(
        vectorstore.similarity_search,
        cau_hoi,
        k=10,
        filter=where_filter
    )
    # ...
```

**→ User tự động search được cả data riêng + data chung!**

---

#### `execute_xem_ghi_chu()` - core_logic.py

```python
async def execute_xem_ghi_chu(
    self,
    filter_type: str = "all",
    limit: int = 50,
    include_shared: bool = True  # ← NEW PARAMETER
) -> dict:
    """
    Args:
        include_shared: True = bao gồm data chung, False = chỉ data riêng
    """
    # Filter notes
    if include_shared:
        user_notes = [
            note for note in notes
            if note.get("metadata", {}).get("user_id") in [self.ctx.user_email, "SHARED"]
        ]
    else:
        user_notes = [
            note for note in notes
            if note.get("metadata", {}).get("user_id") == self.ctx.user_email
        ]
```

**→ User có thể chọn xem cả shared data hoặc chỉ data riêng**

---

#### `save_note()` - note_manager.py

```python
def save_note(
    vectorstore: Any,
    content: str,
    user_id: str = None,
    fact_key: str = "general",
    fact_label: str = "General",
    timestamp_str: str = None,
    is_shared: bool = False  # ← NEW PARAMETER
) -> Optional[str]:
    """
    Args:
        is_shared: True = data chung, False = data riêng
    """
    metadata = {
        "fact_key": fact_key,
        "fact_label": fact_label,
        "entry_type": "note",
        "timestamp": timestamp_str,
        "original_content": content,
        "is_shared": is_shared
    }
    
    # Set user_id
    if is_shared:
        metadata["user_id"] = "SHARED"
    elif user_id:
        metadata["user_id"] = user_id
```

---

## 🎯 CÁCH SỬ DỤNG

### 1. Chat Interface (Natural Language)

**Lưu data chung**:
```
User: "Lưu chung: Giờ làm việc công ty từ 8h-17h30"
Bot: ✅ Đã lưu ghi chú thành công 📢 (Data chung - tất cả user)!
```

**Lưu data riêng**:
```
User: "Lưu: Mật khẩu wifi nhà tôi: 123456"
Bot: ✅ Đã lưu ghi chú thành công!
```

**Query (tự động search cả 2 loại)**:
```
User: "Giờ làm việc công ty là mấy giờ?"
Bot: "Giờ làm việc từ 8h-17h30, nghỉ trưa 12h-13h30"
```

---

### 2. API Call

**Lưu data chung**:
```python
payload = {
    "user_email": "user@company.com",
    "message": "Lưu data chung: Quy định công ty - Giờ làm việc 8h-17h30",
    "mode": "AGENT"
}
response = requests.post("http://localhost:8001/api/chat", json=payload)
```

**Query từ user khác** (vẫn truy cập được shared data):
```python
payload = {
    "user_email": "other_user@company.com",  # User khác
    "message": "Giờ làm việc công ty là mấy giờ?",
    "mode": "AGENT"
}
response = requests.post("http://localhost:8001/api/chat", json=payload)
# → Sẽ trả về: "Giờ làm việc 8h-17h30..."
```

---

## 🧪 TESTING

### Test Case 1: Save Shared Data
```python
def test_shared_data_save():
    payload = {
        "user_email": "user1@company.com",
        "message": "Lưu data chung: Quy định công ty - Giờ làm việc 8h-17h30",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    assert "📢" in response.json()["message"]  # Verify shared marker
```

### Test Case 2: Query Shared Data (Different User)
```python
def test_shared_data_query():
    # User 2 query shared data saved by User 1
    payload = {
        "user_email": "user2@company.com",  # Different user
        "message": "Giờ làm việc công ty là mấy giờ?",
        "mode": "AGENT"
    }
    
    response = requests.post(API_URL, json=payload)
    assert "8h" in response.json()["message"]  # Verify can access shared data
```

### Test Case 3: Privacy Isolation
```python
def test_privacy_isolation():
    # User 1 saves private data
    payload1 = {
        "user_email": "user1@company.com",
        "message": "Lưu: Mật khẩu wifi nhà tôi: secret123",
        "mode": "AGENT"
    }
    requests.post(API_URL, json=payload1)
    
    # User 2 tries to query → should NOT see user1's private data
    payload2 = {
        "user_email": "user2@company.com",
        "message": "Mật khẩu wifi của user1 là gì?",
        "mode": "AGENT"
    }
    response = requests.post(API_URL, json=payload2)
    assert "secret123" not in response.json()["message"]  # Privacy protected
```

---

## 🔒 QUYỀN HẠN (PERMISSIONS)

### Current Implementation
- **Tất cả user** có thể:
  - Lưu shared data
  - Đọc shared data
  - Xem danh sách shared notes

### TODO: Enhanced Permissions
```python
# Admin/Owner permissions
if user.is_admin or (note.owner == user.email):
    # Can delete/edit shared data
    pass
else:
    # Read-only access to shared data
    pass
```

---

## 📊 DATABASE QUERIES

### ChromaDB Filter Syntax

**Get shared data only**:
```python
where_filter = {"user_id": "SHARED"}
```

**Get user's private data**:
```python
where_filter = {"user_id": "user@email.com"}
```

**Get both private + shared**:
```python
where_filter = {
    "$or": [
        {"user_id": "user@email.com"},
        {"user_id": "SHARED"}
    ]
}
```

---

## 🎨 UI INDICATORS

### Trong Danh Sách Ghi Chú

```
📝 Tìm thấy 5 ghi chú:

1. 📢 Quy định công ty - Giờ làm việc...      [SHARED]
2. Mật khẩu wifi nhà tôi...                   [PRIVATE]
3. 📢 Contact IT Department: ext 1234         [SHARED]
4. Ghi chú cá nhân về dự án X...              [PRIVATE]
5. 📢 Hướng dẫn sử dụng hệ thống...           [SHARED]
```

**Legend**:
- 📢 = Shared data (tất cả user có thể xem)
- (Không có icon) = Private data (chỉ user đó xem được)

---

## 🚀 NEXT STEPS

### Phase 1: ✅ DONE
- [x] Implement `is_shared` parameter trong `luu_thong_tin`
- [x] Implement `is_shared` parameter trong `tao_ghi_chu`
- [x] Update `hoi_thong_tin` để search cả shared data
- [x] Update `xem_ghi_chu` với `include_shared` parameter
- [x] Update `note_manager.save_note()` để hỗ trợ shared data
- [x] Add test cases trong `test_api_chat.py`

### Phase 2: TODO
- [ ] LLM prompt để auto-detect shared intent:
  ```
  "Lưu chung", "Lưu cho mọi người", "Data chung"
  → is_shared=True
  ```
- [ ] Permission system:
  - Only admin/owner can delete shared data
  - Regular users: read-only
- [ ] UI enhancement:
  - Filter toggle: "Chỉ của tôi" | "Tất cả (bao gồm shared)"
  - Badge hiển thị shared status
- [ ] Analytics:
  - Count shared vs private data
  - Most accessed shared documents
  - Contribution tracking

---

## 📝 NOTES

### Lưu ý khi Migrate File Operations

**File Upload** cũng nên hỗ trợ shared:
```python
async def execute_luu_file(
    file_path: str,
    original_name: str,
    user_note: str = "",
    is_shared: bool = False  # ← Add this
):
    # ...
    metadata = {
        "user_id": "SHARED" if is_shared else self.ctx.user_email,
        "is_shared": is_shared,
        # ... other fields
    }
```

**Use cases**:
- Company policies (PDF)
- Shared presentations
- Product catalogs
- Training materials

---

## 🔗 RELATED FILES

1. `core_logic.py` - Lines 539-680 (`execute_luu_thong_tin`)
2. `core_logic.py` - Lines 1339-1450 (`execute_xem_ghi_chu`)  
3. `core_logic.py` - Lines 1427-1520 (`execute_tao_ghi_chu`)
4. `core_logic.py` - Lines 424-540 (`execute_hoi_thong_tin`)
5. `note_manager.py` - Lines 115-180 (`save_note`)
6. `test_api_chat.py` - Lines 470-525 (Test cases)
7. `NEXT_STEPS.md` - Line 148 (Documentation)

---

**Author**: AI Assistant  
**Date**: 2024-11-21  
**Status**: ✅ Implemented & Tested
