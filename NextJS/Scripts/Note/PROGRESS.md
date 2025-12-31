# Notes Feature - Progress Tracking

**Started**: 26/12/2024  
**Last Updated**: 27/12/2024

---

## ✅ Phase 1: Planning & Design (COMPLETED)

- [x] Phân tích yêu cầu Notes với attachments
- [x] Thiết kế kiến trúc backend (file storage vs cloud)
- [x] Quyết định: Local disk storage `/uploads/notes/`
- [x] Thiết kế API endpoints
- [x] Thiết kế database schema (PGVector metadata)

---

## ✅ Phase 2: Backend API (COMPLETED)

### File: `/home/itcaohung/AI NEW/note_api.py`

| Endpoint | Method | Status | Description |
|----------|--------|--------|-------------|
| `/api/notes/create-with-files` | POST | ✅ Done | Multipart upload, auto-thumbnail |
| `/api/notes/list` | GET | ✅ Done | Query PostgreSQL direct |
| `/api/notes/search` | POST | ✅ Done | Semantic search via vectorstore |
| `/api/notes/files/{id}/{file}` | GET | ✅ Done | Static file serving |
| `/api/notes/{id}` | DELETE | ✅ Done | Delete note + files |

### Key Features:
- ✅ File validation (type, size)
- ✅ Auto thumbnail generation (200x200px)
- ✅ Path traversal prevention
- ✅ Unique filename handling
- ✅ Rollback on error

### Bug Fixed:
- **Issue**: `list_notes` trả về 0 notes mặc dù đã tạo
- **Root cause**: `note_manager.list_all_notes` dùng dummy vector 1536 dims (OpenAI) nhưng BGE embeddings là 1024 dims
- **Solution**: Query trực tiếp PostgreSQL `langchain_pg_embedding` table với `cmetadata->>'entry_type' = 'note'`

---

## ✅ Phase 3: Frontend - Notes Page (COMPLETED)

### File: `/home/itcaohung/AI NEW/NextJS/src/app/notes/page.tsx`

- [x] Gallery-style grid layout (4 cột)
- [x] Filter tabs theo category
- [x] Modal create form
- [x] Image thumbnails
- [x] Search functionality
- [x] Delete notes

### Components:
| Component | File | Description |
|-----------|------|-------------|
| `NoteCard` | `components/notes/NoteCard.tsx` | Card hiển thị note |
| `ImageUploader` | `components/notes/ImageUploader.tsx` | Drag & drop upload |
| `ImageLightbox` | `components/notes/ImageLightbox.tsx` | Modal xem ảnh full |

---

## ✅ Phase 4: Hexadash Theme (COMPLETED)

### Files Updated:
- `src/app/globals.css` - Color palette, component classes
- `src/app/notes/page.tsx` - Gallery layout
- `src/app/chat/page.tsx` - Chat bubbles, avatar
- `src/components/notes/NoteCard.tsx` - Card styling
- `src/components/notes/ImageUploader.tsx` - Upload zone

### Hexadash Color Palette:
```css
--primary: #8231D3       /* Tím chính */
--secondary: #5840FF     /* Xanh dương */
--success: #01B81A       /* Xanh lá */
--warning: #FA8B0C       /* Cam */
--danger: #ff4d4f        /* Đỏ */
--background: #F8F9FB    /* Nền trang */
--card-bg: #ffffff       /* Nền card */
--border-regular: #F1F2F6
```

### Design Patterns:
- Gradient buttons: `linear-gradient(135deg, #8231D3 0%, #5840FF 100%)`
- Card border radius: 10px
- Input border radius: 6px
- Chat bubble radius: 15px (rounded corners)

---

## 🔨 Phase 5: Chat Integration (TODO)

- [ ] Thêm upload button trong Chat input
- [ ] Preview image trước khi gửi
- [ ] Auto-save chat images as Notes
- [ ] Display images inline trong chat

---

## 📋 Technical Details

### File Storage Structure:
```
/home/itcaohung/AI NEW/uploads/notes/
├── note_abc123/
│   ├── image1.jpg
│   ├── thumb_image1.jpg
│   ├── image2.png
│   └── thumb_image2.png
└── note_def456/
    └── document.pdf
```

### PostgreSQL Query for Notes:
```sql
SELECT id, document, cmetadata 
FROM langchain_pg_embedding 
WHERE cmetadata->>'entry_type' = 'note' 
  AND cmetadata->>'user_id' = 'user@email.com'
ORDER BY cmetadata->>'timestamp' DESC
LIMIT 50;
```

### Thumbnail Generation:
```python
from PIL import Image

with Image.open(input_path) as img:
    img.thumbnail((200, 200), Image.Resampling.LANCZOS)
    img.save(output_path, quality=85)
```

---

## 🚀 Deployment

### Backend restart:
```bash
fuser -k 9001/tcp
cd "/home/itcaohung/AI NEW"
nohup python3 -m uvicorn api_server:app --host 0.0.0.0 --port 9001 > /tmp/api_server.log 2>&1 &
```

### Frontend rebuild & restart:
```bash
cd "/home/itcaohung/AI NEW/NextJS"
npm run build
fuser -k 3002/tcp
PORT=3002 nohup npm run start > /tmp/nextjs-ai.log 2>&1 &
```

---

## 📌 Key Decisions

| Decision | Choice | Reason |
|----------|--------|--------|
| File Storage | Local disk | Simpler, no cloud dependency |
| Thumbnail Size | 200x200px | Balance quality/performance |
| Max Files/Note | 5 | Prevent abuse |
| Max File Size | 10MB | Reasonable for images |
| Styling | Hexadash | Consistent with template |
| List Notes Query | Direct PostgreSQL | Bypass embedding dimension mismatch |
