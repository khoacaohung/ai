# TODO - NextJS AI Assistant Frontend

## ✅ Đã hoàn thành

### Phase 1: Authentication & Core Pages
- [x] **OAuth2 Login với OCRM**
  - Tự động login nếu đã có session OCRM
  - Fix JWT algorithm (HS256 vs RS256)
  - Scope "all" không dùng "openid"

- [x] **Trang Chat** (`/chat`) - Hexadash Style
  - Gọi API `/chat` với streaming
  - Render Markdown response
  - Hiển thị loading animation
  - Avatar robot cho AI, bubble messages
  - Quick actions buttons

- [x] **Trang Tasks** (`/tasks`)
  - Lấy danh sách tasks từ `/api/filter-user-tasks`
  - Filter theo trạng thái
  - Hoàn thành task `/api/complete-task`
  - Xác nhận task `/api/acknowledge-task`

### Phase 2: Notes Feature (27/12/2024)
- [x] **Backend API** (`note_api.py`)
  - `POST /api/notes/create-with-files` - Tạo ghi chú với file đính kèm
  - `GET /api/notes/list` - Danh sách ghi chú (query PostgreSQL direct)
  - `POST /api/notes/search` - Tìm kiếm semantic
  - `GET /api/notes/files/<note_id>/<filename>` - Serve files
  - `DELETE /api/notes/<note_id>` - Xóa ghi chú + files

- [x] **Frontend Notes Page** (`/notes`) - Hexadash Gallery Style
  - Grid layout 4 cột với cards nhỏ
  - Filter tabs theo category
  - Modal create form
  - Image thumbnails với lightbox
  - Search functionality

- [x] **Hexadash Theme Integration**
  - Cập nhật `globals.css` với color palette
  - Redesign Chat page theo Hexadash
  - Redesign Notes page theo Gallery style

---

## 🎨 Hexadash Style Guidelines

### Color Palette (CSS Variables)
```css
:root {
  /* Primary */
  --primary: #8231D3;           /* Tím chính */
  --primary-hover: #6726A8;
  --primary-transparent: rgba(130, 49, 211, 0.082);
  
  /* Secondary */
  --secondary: #5840FF;         /* Xanh dương */
  --secondary-hover: #3520C8;
  
  /* Status Colors */
  --success: #01B81A;           /* Xanh lá */
  --warning: #FA8B0C;           /* Cam */
  --danger: #ff4d4f;            /* Đỏ */
  --info: #00AAFF;              /* Xanh nhạt */
  
  /* Neutral */
  --dark: #0A0A0A;              /* Text đậm */
  --body: #404040;              /* Text thường */
  --light: #747474;             /* Text nhạt */
  
  /* Backgrounds */
  --background: #F8F9FB;        /* Page background */
  --card-bg: #ffffff;           /* Card background */
  --border-regular: #F1F2F6;    /* Border nhẹ */
  --border-normal: #E3E6EF;     /* Border thường */
}
```

### Component Classes
```css
/* Buttons */
.hexadash-btn-primary {
  background: linear-gradient(135deg, var(--primary) 0%, #9a4dff 100%);
  color: #fff;
  border-radius: 6px;
  padding: 10px 20px;
}

/* Cards */
.hexadash-card {
  background: var(--card-bg);
  border: 1px solid var(--card-border);
  border-radius: 10px;
  box-shadow: 0 5px 20px rgba(160, 160, 160, 0.05);
}

/* Inputs */
.hexadash-input {
  height: 44px;
  border: 1px solid var(--border-normal);
  border-radius: 6px;
}

/* Badges */
.hexadash-badge-primary {
  background: var(--primary-transparent);
  color: var(--primary);
}
```

### Layout Rules
- **Container max-width**: 7xl (1280px) cho gallery, 4xl (896px) cho form
- **Grid gap**: 6 (24px) cho gallery, 4-5 cho forms
- **Border radius**: 10px cho cards, 6px cho buttons/inputs
- **Font family**: Jost (Google Fonts)

### Chat Message Bubbles
```jsx
// User message - canh phải, gradient tím
style={{ 
  background: 'linear-gradient(135deg, #8231D3 0%, #5840FF 100%)',
  borderRadius: '15px 15px 0 15px'
}}

// AI message - canh trái, nền xám nhạt
style={{ 
  background: '#F8F9FB',
  borderRadius: '15px 15px 15px 0'
}}
```

---

## 🔨 Cần làm tiếp

### 1. Chat Integration - Upload Image ✅ (27/12/2024)
- [x] Thêm button upload ảnh trong Chat input
- [x] Preview ảnh trước khi gửi
- [x] Tự động lưu ảnh chat thành Note via `/api/notes/create-with-files`
- [x] Hiển thị image inline trong chat
- [x] Lightbox xem ảnh full
- [x] Button "Lưu thành Note" cho mỗi message

### 2. Mở rộng Tasks - Hexadash Style
- [ ] Redesign Tasks page theo Hexadash
- [ ] Form tạo task mới (`/api/create-task`)
- [ ] Chỉnh sửa task (`/api/update-task`)
- [ ] Xóa task (`/api/delete-task`)
- [ ] Modal chi tiết task
- [ ] Kanban view (drag & drop)

### 3. Chat Improvements
- [ ] Hiển thị Tool outputs (sản phẩm, biểu đồ)
- [ ] Render Custom Elements
- [ ] Lưu chat history vào localStorage
- [ ] Voice input

### 4. Push Notifications
- [ ] Tích hợp Firebase Cloud Messaging
- [ ] Service Worker cho web push
- [ ] Hiển thị notification trong app

### 5. UI/UX Improvements
- [ ] Dark/Light mode toggle
- [ ] Responsive sidebar navigation
- [ ] Profile page
- [ ] Settings page

---

## 📁 API Endpoints (Backend Port 9001)

| Method | Endpoint | Mô tả | Status |
|--------|----------|-------|--------|
| POST | `/chat` | Chat với AI (streaming) | ✅ Done |
| POST | `/api/filter-user-tasks` | Lấy tasks của user | ✅ Done |
| POST | `/api/complete-task` | Hoàn thành task | ✅ Done |
| POST | `/api/acknowledge-task` | Xác nhận nhận task | ✅ Done |
| POST | `/api/notes/create-with-files` | Tạo ghi chú + files | ✅ Done |
| GET | `/api/notes/list` | Danh sách ghi chú | ✅ Done |
| POST | `/api/notes/search` | Tìm kiếm ghi chú | ✅ Done |
| GET | `/api/notes/files/{id}/{file}` | Serve file | ✅ Done |
| DELETE | `/api/notes/{id}` | Xóa ghi chú | ✅ Done |
| POST | `/api/create-task` | Tạo task mới | ❌ TODO |
| POST | `/api/update-task` | Cập nhật task | ❌ TODO |
| POST | `/api/delete-task` | Xóa task | ❌ TODO |

---

## 🔧 Ghi chú kỹ thuật

### Environment Variables (.env.local)
```env
NEXTAUTH_URL=https://ai.oshima.vn
NEXTAUTH_SECRET=<secret>
OCRM_CLIENT_ID=<id>
OCRM_CLIENT_SECRET=<secret>
NEXT_PUBLIC_API_URL=https://ai.oshima.vn/api
```

### Khởi động
```bash
# Development
npm run dev

# Production
npm run build
PORT=3002 npm run start
```

### Service restart
```bash
# Backend
pkill -f "uvicorn api_server"
cd "/home/itcaohung/AI NEW"
nohup python3 -m uvicorn api_server:app --host 0.0.0.0 --port 9001 > /tmp/api_server.log 2>&1 &

# Frontend
fuser -k 3002/tcp
cd "/home/itcaohung/AI NEW/NextJS"
PORT=3002 nohup npm run start > /tmp/nextjs-ai.log 2>&1 &
```

### File Locations
- **Uploads**: `/home/itcaohung/AI NEW/uploads/notes/<note_id>/`
- **Thumbnails**: `thumb_<filename>` trong cùng folder
- **Note API**: `/home/itcaohung/AI NEW/note_api.py`
- **Frontend**: `/home/itcaohung/AI NEW/NextJS/`

---

## 📝 Changelog

### 27/12/2024
- ✅ Implement Notes feature với file attachments
- ✅ Backend API: create, list, search, delete notes
- ✅ Auto thumbnail generation (200x200px, Pillow)
- ✅ Frontend Gallery-style Notes page
- ✅ Hexadash Theme integration
- ✅ Redesign Chat page với message bubbles
- ✅ Fix bug: list_notes query trực tiếp PostgreSQL (bypass embedding dimension mismatch)
