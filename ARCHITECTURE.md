# Kiến Trúc Hệ Thống

## Tổng Quan
**`app.py`** là cổng chính (main gateway) nhận request từ:
- **Chainlit UI** - trả về theo format Chainlit
- **API calls** - trả về theo chuẩn OpenAI

## Các Module Đã Tách

### ✅ 1. Data Layer (Đã tách)
- **`data_layer_postgres.py`** - PostgreSQL data access layer
- **`postgres_utils.py`** - PostgreSQL utilities & connection
- **Logic**: Xử lý kết nối database, queries, transactions

### ✅ 2. Task Manager (Đã tách)
- **`task_manager.py`** - Task management logic
- **Functions**:
  - `create_task()`, `get_tasks()`, `update_task()`, `complete_task()`, `delete_task()`
  - `get_upcoming_tasks()`, `get_overdue_tasks()`, `get_task_stats()`
  - Task acknowledgments: `acknowledge_task()`, `get_pending_acknowledgments()`
- **Logic**: CRUD operations cho tasks, recurrence, priority, assignments

### ✅ 3. User Auth (Đã tách)
- **`user_auth_postgres.py`** - User authentication với PostgreSQL
- **Logic**: Login, registration, password hashing, session management

### ✅ 4. Note Manager (Đã tách)
- **`note_manager.py`** - Note management
- **Logic**: CRUD cho notes, search, categorization

### ✅ 5. File Manager (Đã tách)
- **`file_manager.py`** - File upload/download management
- **Logic**: File storage, retrieval, metadata

### ✅ 6. Scheduler Jobs (Đã tách)
- **`scheduler_jobs.py`** - Background job scheduling
- **Logic**: Cron jobs, recurring tasks, notifications

### ✅ 7. Reminder Manager (Đã tách)
- **`reminder_manager.py`** - Reminder/scheduled job management
- **Functions**:
  - `find_reminders_by_text()`, `delete_reminder_by_text()`
  - `list_active_reminders()`, `remove_reminder()`
  - `get_job_kind()`, `format_datetime()`
  - Helpers: `parse_hour_minute()`, `sanitize_filename()`, `VN_DOW`
- **Logic**: Tìm kiếm, quản lý, xóa reminders, xử lý escalation

### ✅ 8. OCRM API Manager (Đã tách)
- **`ocrm_api.py`** - OCRM API integration
- **Functions**:
  - Product APIs: `search_products()`, `get_product_detail()`, `get_multiple_product_details()`
  - Dashboard: `get_chart_dashboard()`
  - User: `get_user_info()`, `change_password()`
  - Notification: `send_push_notification()`
  - Formatters: `format_product_list_markdown()`, `format_product_detail_markdown()`, `format_product_detail_clean()`
- **Logic**: Gọi API OCRM, parse response, format dữ liệu sản phẩm & báo cáo

## Luồng Hoạt Động

```
User Request (Chainlit/API)
         ↓
    ┌─────────┐
    │ app.py  │  ← Main Gateway
    └─────────┘
         ↓
    ┌──────────────────────────────┐
    │  Route to appropriate module │
    └──────────────────────────────┘
         ↓
    ┌─────────────────────────────────────────┐
    │  task_manager.py                        │
    │  note_manager.py                        │
    │  file_manager.py                        │
    │  user_auth_postgres.py                  │
    │  reminder_manager.py                    │
    │  ocrm_api.py                            │
    └─────────────────────────────────────────┘
         ↓
    ┌─────────────────────────────────────────┐
    │  data_layer_postgres.py                 │
    │  postgres_utils.py                      │
    └─────────────────────────────────────────┘
         ↓
    PostgreSQL Database
```

## Response Format

### Chainlit Response
```python
await cl.Message(content="...").send()
```

### OpenAI API Response
```json
{
  "choices": [{
    "message": {
      "role": "assistant",
      "content": "..."
    }
  }]
}
```

## Nguyên Tắc
1. **`app.py`** chỉ handle routing và format response
2. **Business logic** nằm trong các module riêng biệt
3. **Database access** qua `data_layer_postgres.py` hoặc module-specific functions
4. **Không duplicate logic** - mỗi function chỉ ở 1 nơi
5. **Import modules** khi cần: `import task_manager as tm`

## Các Module Cần Tách Tiếp (Nếu Cần)

### 🔄 Memory/Embedding
- Tách vector database operations
- Embedding generation & search

### 🔄 LLM Integration
- OpenAI/Anthropic API calls
- Prompt engineering helpers

### 🔄 Chat/Message Handler
- Message routing & formatting
- Response type detection (Carousel, Grid, etc.)

---
**Lưu ý**: Khi tách module mới, **giữ nguyên logic**, chỉ di chuyển code vào file riêng và import lại trong `app.py`.

## Import Modules trong app.py

```python
# Business Logic Modules
import task_manager as tm
import note_manager as nm
import file_manager as fm
import user_auth_postgres as uap
import reminder_manager as rm
import ocrm_api as ocrm

# Ví dụ sử dụng
# Tìm sản phẩm
products = await ocrm.search_products("máy cắt cỏ", user_id, get_all_pages=True)

# Lấy chi tiết
details = await ocrm.get_multiple_product_details(products, user_id)

# Format kết quả
clean_data = [ocrm.format_product_detail_clean(p, d) for p, d in zip(products, details)]
markdown = ocrm.format_product_list_markdown(products)

# Báo cáo dashboard
chart_data = await ocrm.get_chart_dashboard()
```
