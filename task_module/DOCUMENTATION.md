# Task Module Documentation

## Tổng quan

Module `task_module` quản lý tất cả các chức năng liên quan đến **Task Management** trong hệ thống AI Assistant. Module được refactor từ `app.py` để giảm độ phức tạp và dễ bảo trì hơn.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                             │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐              ┌─────────────────┐          │
│  │   Chainlit UI   │              │   External Apps │          │
│  │   (port 8003)   │              │   (Mobile/Web)  │          │
│  │                 │              │                 │          │
│  │  TaskGrid.jsx   │              │                 │          │
│  │  TaskFilter.jsx │              │                 │          │
│  └────────┬────────┘              └────────┬────────┘          │
│           │                                │                    │
│           │  apiBaseUrl prop               │  Direct API call   │
│           ▼                                ▼                    │
├─────────────────────────────────────────────────────────────────┤
│                         API LAYER                               │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                    API Server (FastAPI)                     ││
│  │                      Port 8001                              ││
│  │                                                             ││
│  │  Endpoints:                                                 ││
│  │  • POST /api/edit-task         - Cập nhật task             ││
│  │  • POST /api/complete-task     - Hoàn thành task           ││
│  │  • POST /api/delete-task       - Xóa task                  ││
│  │  • POST /api/acknowledge-task  - Xác nhận nhận task        ││
│  │  • GET  /api/task-acknowledgments/{id}                     ││
│  │  • POST /api/filter-user-tasks - Lọc tasks theo users      ││
│  │  • POST /api/create-task-with-users                        ││
│  │  • GET  /api/get-users         - Lấy danh sách users       ││
│  └────────────────────────┬────────────────────────────────────┘│
│                           │                                     │
├───────────────────────────┼─────────────────────────────────────┤
│                      CORE LAYER                                 │
├───────────────────────────┼─────────────────────────────────────┤
│                           ▼                                     │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                    task_module/                             ││
│  │  ┌─────────────────┐  ┌─────────────────────────────────┐  ││
│  │  │ task_manager.py │  │ task_notification_manager.py    │  ││
│  │  │ (CRUD Core)     │  │ (Push notifications)            │  ││
│  │  └────────┬────────┘  └─────────────────────────────────┘  ││
│  │           │                                                 ││
│  │  ┌────────┴────────┐  ┌─────────────────────────────────┐  ││
│  │  │ task_tools.py   │  │ task_ui_manager.py              │  ││
│  │  │ (LangChain)     │  │ (Chainlit UI helpers)           │  ││
│  │  └─────────────────┘  └─────────────────────────────────┘  ││
│  └────────────────────────┬────────────────────────────────────┘│
│                           │                                     │
├───────────────────────────┼─────────────────────────────────────┤
│                      DATA LAYER                                 │
├───────────────────────────┼─────────────────────────────────────┤
│                           ▼                                     │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                     PostgreSQL                              ││
│  │                                                             ││
│  │  Tables:                                                    ││
│  │  • tasks              - Task data                          ││
│  │  • task_acknowledgments - User confirmations               ││
│  │  • users              - User accounts                      ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

## Data Flow

```
User Action (Click Edit) 
    │
    ▼
TaskGrid.jsx 
    │ fetch(`${apiBaseUrl}/api/edit-task`, {...})
    ▼
API Server (api_server.py)
    │ from task_module import task_manager as tm
    │ tm.update_task(...)
    ▼
task_manager.py
    │ PostgreSQL query
    ▼
PostgreSQL Database
    │
    ▼
Response back to UI
```

## Cấu trúc thư mục

```
task_module/
├── __init__.py              # Package initialization & exports
├── task_manager.py          # PostgreSQL CRUD operations
├── task_notification_manager.py  # Notification queue & delivery
├── task_ui_manager.py       # Chainlit UI display functions
├── task_tools.py            # LangChain agent tools
└── DOCUMENTATION.md         # File này
```

## Modules

### 1. task_manager.py

**Mục đích**: CRUD operations cho tasks trong PostgreSQL.

**Database**: PostgreSQL (via `postgres_utils.py`)

**Constants**:
```python
TASK_STATUS_PENDING = "pending"                    # Task chưa được giao
TASK_STATUS_PENDING_ACCEPTANCE = "pending_acceptance"  # Đang chờ xác nhận
TASK_STATUS_IN_PROGRESS = "in_progress"            # Đang thực hiện
TASK_STATUS_COMPLETED = "completed"                # Hoàn thành
```

**Các hàm chính**:

| Hàm | Mô tả |
|-----|-------|
| `create_task(user_email, title, ...)` | Tạo task mới |
| `get_tasks(user_email, status, ...)` | Lấy danh sách tasks |
| `get_task_by_id(task_id)` | Lấy task theo ID |
| `update_task(task_id, user_email, ...)` | Cập nhật task |
| `complete_task(task_id, user_email)` | Đánh dấu hoàn thành |
| `delete_task(task_id, user_email)` | Xóa task |
| `get_task_stats(user_email)` | Thống kê tasks |
| `get_upcoming_tasks(user_email, limit)` | Tasks sắp đến hạn |
| `get_overdue_tasks(user_email)` | Tasks quá hạn |
| `get_tasks_with_recurrence()` | Tasks có lịch lặp |

**Acknowledgment Functions** (Xác nhận nhận việc):

| Hàm | Mô tả |
|-----|-------|
| `create_acknowledgment_request(task_id, email)` | Tạo yêu cầu xác nhận |
| `acknowledge_task(task_id, user_email)` | User xác nhận nhận task |
| `get_acknowledgment_status(task_id)` | Trạng thái xác nhận |
| `get_pending_acknowledgments(user_email)` | Tasks chưa xác nhận |
| `get_tasks_pending_acceptance_for_user(email)` | Tasks đang chờ user này |
| `get_tasks_with_acknowledgment_status(email)` | Tasks kèm ack status |

**Ví dụ sử dụng**:
```python
from task_module import task_manager as tm

# Tạo task
task_id = tm.create_task(
    user_email="user@example.com",
    title="Họp dự án",
    due_date=datetime(2024, 12, 25, 14, 0),
    priority="high",
    tags=["meeting", "work"],
    assigned_to="teammate@example.com",
    assigned_by="user@example.com"
)

# Lấy tasks
tasks = tm.get_tasks(user_email="user@example.com", status="pending")

# Hoàn thành task
tm.complete_task(task_id, "user@example.com")
```

---

### 2. task_notification_manager.py

**Mục đích**: Quản lý notification queue và delivery cho task assignments.

**Database**: SQLite (`task_notifications.sqlite`)

**Global Variables** (inject từ app.py):
- `TASK_ACK_STATUS`: Dict tracking acknowledgment status
- `ACTIVE_SESSION_QUEUES`: Dict mapping session_id → asyncio.Queue

**Các hàm chính**:

| Hàm | Mô tả |
|-----|-------|
| `init_notification_db()` | Khởi tạo SQLite database |
| `queue_task_notification(task_id, ...)` | Thêm notification vào queue |
| `fetch_pending_task_notifications_sync()` | Lấy notifications chưa gửi |
| `mark_notifications_sent_sync(ids)` | Đánh dấu đã gửi |
| `dispatch_task_notification(noti)` | Gửi notification đến user |
| `deliver_pending_task_notifications()` | Gửi tất cả pending notifications |
| `task_notification_poller()` | Background poller (APScheduler) |

**Setup trong app.py**:
```python
from task_module import task_notification_manager as tnm

# Inject global references
tnm.set_global_refs(TASK_ACK_STATUS, ACTIVE_SESSION_QUEUES)

# Khởi tạo database
tnm.init_notification_db()

# Start APScheduler job
scheduler.add_job(
    tnm.task_notification_poller,
    'interval',
    seconds=5,
    id='task_notification_poller'
)
```

---

### 3. task_ui_manager.py

**Mục đích**: Hiển thị UI cho tasks trong Chainlit.

**Dependencies**: Chainlit, task_manager

**Các hàm chính**:

| Hàm | Mô tả |
|-----|-------|
| `ui_show_tasks_grid(user_email, filter_status)` | Hiển thị TaskGrid CustomElement |
| `ui_show_pending_acceptance_tasks(user_email)` | Hiển thị tasks chờ xác nhận |
| `ui_show_task_stats(user_email)` | Hiển thị thống kê |
| `ui_show_uncompleted_tasks_legacy(...)` | Legacy function (deprecated) |
| `ui_show_completed_tasks_legacy(...)` | Legacy function (deprecated) |

**Setup trong app.py**:
```python
from task_module import task_ui_manager as tui

# Inject helper functions
tui.set_helper_functions(fmt_dt_fn=format_datetime)
```

**Ví dụ sử dụng**:
```python
# Trong Chainlit handler
@cl.on_chat_start
async def on_chat_start():
    user_email = cl.user_session.get("user_email")
    
    # Kiểm tra pending tasks khi login
    await tui.ui_show_pending_acceptance_tasks(user_email)

# Action callback
@cl.action_callback("view_tasks")
async def handle_view_tasks(action):
    user_email = cl.user_session.get("user_email")
    await tui.ui_show_tasks_grid(user_email, filter_status="uncompleted")
```

---

### 4. task_tools.py

**Mục đích**: Cung cấp LangChain tools cho AI Agent để quản lý tasks.

**Dependencies**: Chainlit, LangChain, task_manager

**Các tools**:

| Tool | Mô tả |
|------|-------|
| `tao_cong_viec` | ➕ Tạo task mới |
| `danh_dau_hoan_thanh` | ✅ Đánh dấu hoàn thành |
| `xoa_cong_viec` | 🗑️ Xóa task |
| `sua_cong_viec` | ✏️ Cập nhật task |
| `xem_danh_sach_cong_viec` | 📋 Xem danh sách tasks |
| `xem_thong_ke_cong_viec` | 📊 Xem thống kê |
| `xac_nhan_nhan_viec` | ✅ Xác nhận nhận việc |

**Setup trong app.py**:
```python
from task_module import task_tools

# Inject helper functions
task_tools.set_helper_functions(
    parse_when_fn=parse_when_to_dt,
    search_users_fn=search_users_by_name,
    ask_selection_fn=ask_user_selection
)

# Get tools for agent
def setup_tools():
    llm = cl.user_session.get("llm_logic")
    tools = task_tools.get_task_tools(llm=llm)
    return tools
```

---

## Flow xử lý Task

### 1. Tạo Task (có giao cho người khác)

```
User: "Giao cho Hùng việc nộp báo cáo ngày mai 3 giờ"
    ↓
tao_cong_viec() tool
    ↓
search_users_by_name("Hùng")
    ↓
task_manager.create_task()
    ├── status = "pending_acceptance"
    └── create_acknowledgment_request()
    ↓
queue_task_notification()
    ↓
[APScheduler] task_notification_poller()
    ↓
dispatch_task_notification() → User's session queue
    ↓
User Hùng login → Nhận notification
    ↓
acknowledge_task() → status = "in_progress"
```

### 2. Tạo Task (cho bản thân)

```
User: "Nhắc tôi họp lúc 2 giờ chiều"
    ↓
tao_cong_viec() tool
    ↓
task_manager.create_task()
    ├── status = "pending"
    └── assigned_to = None
    ↓
✅ Task created successfully
```

### 3. Xem Tasks khi Login

```
User login
    ↓
on_chat_start()
    ↓
ui_show_pending_acceptance_tasks()
    ↓
get_tasks_pending_acceptance_for_user()
    ↓
[If > 3 tasks] → TaskGrid CustomElement
[If 1-3 tasks] → Action buttons
    ↓
User click "✅ Xác nhận"
    ↓
acknowledge_task() → status = "in_progress"
```

---

## Database Schema

### PostgreSQL: `tasks` table

```sql
CREATE TABLE tasks (
    id SERIAL PRIMARY KEY,
    user_email VARCHAR(255) NOT NULL,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    due_date VARCHAR(50),
    priority VARCHAR(20) DEFAULT 'medium',
    tags JSONB,
    status VARCHAR(50) DEFAULT 'pending',
    assigned_to VARCHAR(500),
    assigned_by VARCHAR(255),
    recurrence_rule VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

### PostgreSQL: `task_acknowledgments` table

```sql
CREATE TABLE task_acknowledgments (
    id SERIAL PRIMARY KEY,
    task_id INTEGER REFERENCES tasks(id) ON DELETE CASCADE,
    user_email VARCHAR(255) NOT NULL,
    acknowledged BOOLEAN DEFAULT FALSE,
    acknowledged_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(task_id, user_email)
);
```

### SQLite: `task_notifications.sqlite`

```sql
CREATE TABLE task_notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    task_title TEXT,
    task_description TEXT,
    assigned_to_email TEXT NOT NULL,
    assigned_by_email TEXT,
    assigned_by_name TEXT,
    sent INTEGER DEFAULT 0,
    sent_at TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
```

---

## Migration từ app.py

Khi di chuyển code từ app.py sang task_module, cần:

1. **Cập nhật imports trong app.py**:
```python
# Thay thế
import task_manager as tm

# Bằng
from task_module import task_manager as tm
from task_module import task_notification_manager as tnm
from task_module import task_ui_manager as tui
from task_module import task_tools
```

2. **Inject helper functions**:
```python
# Sau khi định nghĩa các hàm helper
tnm.set_global_refs(TASK_ACK_STATUS, ACTIVE_SESSION_QUEUES)
tui.set_helper_functions(fmt_dt_fn=format_datetime)
task_tools.set_helper_functions(
    parse_when_fn=parse_when_to_dt,
    search_users_fn=search_users_by_name,
    ask_selection_fn=ask_user_selection
)
```

3. **Xóa các hàm duplicate** trong app.py (đã move sang modules).

---

## Testing

```bash
# Test imports
python -c "from task_module import task_manager; print('OK')"

# Test all modules
python -c "
from task_module import task_manager as tm
from task_module import task_notification_manager as tnm
from task_module import task_ui_manager as tui
from task_module import task_tools
print('All imports OK')
"
```

---

## Changelog

### v1.0.0 (2024-12-01)
- Initial release
- Refactored from app.py (~1500 lines of task code)
- Created 4 modules: task_manager, task_notification_manager, task_ui_manager, task_tools
- Added comprehensive documentation

## API Integration

### Frontend API Configuration

TaskGrid và TaskFilterPanel components sử dụng `apiBaseUrl` prop để gọi API server:

```javascript
// Trong component
const apiBaseUrl = data.apiBaseUrl || '';  // Fallback to relative path for nginx

// API calls
fetch(`${apiBaseUrl}/api/edit-task`, {...});
fetch(`${apiBaseUrl}/api/complete-task`, {...});
```

### Backend Props Configuration

Khi tạo CustomElement, truyền `apiBaseUrl`:

```python
from app import API_BASE_URL  # hoặc os.getenv("API_BASE_URL", "http://localhost:8001")

cl.CustomElement(
    name="TaskGrid",
    props={
        "tasks": tasks_data,
        "apiBaseUrl": API_BASE_URL,
        "currentUserEmail": user_email
    }
)
```

### Environment Variables

```bash
# .env
API_SERVER_PORT=8001
API_BASE_URL=http://localhost:8001  # Development
# API_BASE_URL=  # Production (empty for nginx proxy)
```

### Available API Endpoints (api_server.py)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/get-users` | GET | Lấy danh sách users |
| `/api/edit-task` | POST | Cập nhật task |
| `/api/complete-task` | POST | Đánh dấu task hoàn thành |
| `/api/delete-task` | POST | Xóa task |
| `/api/acknowledge-task` | POST | Xác nhận nhận task |
| `/api/task-acknowledgments/{id}` | GET | Lấy acknowledgments của task |
| `/api/filter-user-tasks` | POST | Lọc tasks theo users |
| `/api/create-task-with-users` | POST | Tạo task và gán users |
