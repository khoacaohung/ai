# Notes Feature - Implementation Plan

> **Mục tiêu**: Ghi chú với hình ảnh đính kèm, tìm kiếm hiển thị thumbnails, tích hợp Chat + trang Notes riêng

---

## 📋 Tổng quan Kiến trúc

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (NextJS)                         │
│  ┌─────────────────┐       ┌─────────────────────────────────┐  │
│  │ /chat           │       │ /notes                          │  │
│  │ + Image Upload  │       │ + List / Search / Create        │  │
│  └────────┬────────┘       └─────────────┬───────────────────┘  │
└───────────┼──────────────────────────────┼──────────────────────┘
            │                              │
            ▼                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      BACKEND (FastAPI :9001)                     │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ /api/notes/*                                              │   │
│  │ - create-with-files (POST, multipart)                     │   │
│  │ - list (GET, với attachments)                             │   │
│  │ - search (POST, semantic search)                          │   │
│  │ - files/<note_id>/<filename> (GET, serve files)           │   │
│  │ - <note_id> (DELETE)                                      │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                   │
│                              ▼                                   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ PostgreSQL (PGVector) + Local File Storage               │   │
│  │ • /uploads/notes/<note_id>/<filename>                     │   │
│  │ • /uploads/notes/<note_id>/thumb_<filename>               │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📁 Cấu trúc thư mục

```
/home/itcaohung/AI NEW/
├── api_server.py              # Thêm các API endpoints mới
├── note_manager.py            # Sửa để hỗ trợ attachments
├── uploads/
│   └── notes/
│       └── <note_id>/
│           ├── image1.png
│           ├── thumb_image1.png
│           └── ...
│
└── NextJS/
    ├── Scripts/
    │   └── Note/
    │       ├── IMPLEMENTATION.md     # File này
    │       └── PROGRESS.md           # Theo dõi tiến độ
    │
    └── src/
        ├── app/
        │   ├── chat/
        │   │   └── page.tsx          # Thêm image upload
        │   └── notes/
        │       └── page.tsx          # Trang Notes mới
        │
        ├── components/
        │   ├── NoteCard.tsx          # Component hiển thị note
        │   ├── ImageUploader.tsx     # Component upload ảnh
        │   ├── ImageLightbox.tsx     # Modal xem ảnh full
        │   └── NoteForm.tsx          # Form tạo/sửa note
        │
        └── lib/
            └── notes-api.ts          # API client cho Notes
```

---

## 📊 Database Schema

### PGVector Metadata

```json
{
  "id": "note_<uuid>",
  "content": "Nội dung ghi chú text để embedding...",
  "metadata": {
    "entry_type": "note",
    "fact_key": "general",
    "fact_label": "General",
    "user_id": "user@example.com",
    "timestamp": "2025-12-27T18:00:00+07:00",
    "original_content": "Nội dung gốc",
    
    // Attachments (mới)
    "has_attachments": true,
    "attachment_count": 2,
    "attachments": [
      {
        "type": "image",
        "filename": "design.png",
        "original_name": "Screenshot 2025-12-27.png",
        "mime_type": "image/png",
        "size_bytes": 245000,
        "width": 1920,
        "height": 1080
      }
    ]
  }
}
```

### File Storage (Local)

```
/home/itcaohung/AI NEW/uploads/notes/
└── note_abc123/
    ├── design.png              # Original
    ├── thumb_design.png        # Thumbnail (200x200)
    └── document.pdf            # Non-image files
```

---

## 🔌 API Endpoints

### 1. `POST /api/notes/create-with-files`

**Request** (multipart/form-data):
```
content: "Mẫu thiết kế mới cho khách hàng ABC"
user_email: "user@example.com"
auto_classify: true
files[]: <binary file 1>
files[]: <binary file 2>
```

**Response**:
```json
{
  "success": true,
  "note_id": "note_abc123",
  "fact_key": "design",
  "fact_label": "Thiết kế",
  "attachments": [
    {
      "filename": "design.png",
      "url": "/api/notes/files/note_abc123/design.png",
      "thumbnail_url": "/api/notes/files/note_abc123/thumb_design.png"
    }
  ],
  "message": "✅ Đã lưu ghi chú với 2 file đính kèm"
}
```

---

### 2. `GET /api/notes/list`

**Request** (query params):
```
user_email=user@example.com
limit=50
offset=0
include_attachments=true
```

**Response**:
```json
{
  "success": true,
  "notes": [
    {
      "id": "note_abc123",
      "content": "Mẫu thiết kế mới...",
      "fact_label": "Thiết kế",
      "timestamp": "2025-12-27T18:00:00+07:00",
      "attachments": [
        {
          "type": "image",
          "filename": "design.png",
          "thumbnail_url": "/api/notes/files/note_abc123/thumb_design.png",
          "url": "/api/notes/files/note_abc123/design.png"
        }
      ]
    }
  ],
  "total": 45,
  "has_more": true
}
```

---

### 3. `POST /api/notes/search`

**Request**:
```json
{
  "query": "thiết kế khách hàng",
  "user_email": "user@example.com",
  "max_results": 20,
  "include_attachments": true
}
```

**Response**:
```json
{
  "success": true,
  "results": [
    {
      "id": "note_abc123",
      "content": "Mẫu thiết kế mới cho khách hàng ABC",
      "relevance_score": 0.92,
      "highlight": "Mẫu **thiết kế** mới cho **khách hàng** ABC",
      "attachments": [...]
    }
  ],
  "query": "thiết kế khách hàng",
  "total_found": 5
}
```

---

### 4. `GET /api/notes/files/<note_id>/<filename>`

Serve file tĩnh từ `/uploads/notes/`.

**Headers:**
- `Content-Type`: tự động detect
- `Cache-Control`: max-age=86400 (1 ngày)

---

### 5. `DELETE /api/notes/<note_id>`

**Request**:
```json
{
  "user_email": "user@example.com"
}
```

**Response**:
```json
{
  "success": true,
  "message": "Đã xóa ghi chú và 2 file đính kèm"
}
```

---

## 🎨 Frontend Components

### 1. ImageUploader

```tsx
// Drag & drop hoặc click để chọn file
// Preview ảnh trước khi gửi
// Hiển thị progress upload

interface ImageUploaderProps {
  onFilesSelected: (files: File[]) => void;
  maxFiles?: number;       // default: 5
  maxSizeMB?: number;      // default: 10
  acceptTypes?: string[];  // default: ['image/*']
}
```

### 2. NoteCard

```tsx
// Hiển thị 1 ghi chú với thumbnails
// Click thumbnail → mở lightbox
// Badge số lượng ảnh nếu > 1

interface NoteCardProps {
  note: Note;
  onDelete?: (noteId: string) => void;
  onEdit?: (note: Note) => void;
}
```

### 3. ImageLightbox

```tsx
// Modal xem ảnh full size
// Swipe/Arrow để chuyển ảnh
// Zoom in/out

interface ImageLightboxProps {
  images: Attachment[];
  initialIndex: number;
  onClose: () => void;
}
```

---

## ✅ Checklist Triển khai

### Phase 1: Backend Core
- [ ] Tạo thư mục `/uploads/notes/`
- [ ] Thêm Pydantic models cho attachments
- [ ] API `POST /api/notes/create-with-files`
- [ ] API `GET /api/notes/files/<note_id>/<filename>`
- [ ] Function tạo thumbnail (Pillow)
- [ ] API `GET /api/notes/list` (cập nhật)
- [ ] API `POST /api/notes/search` (cập nhật)
- [ ] API `DELETE /api/notes/<note_id>`

### Phase 2: Frontend - Notes Page
- [ ] Tạo trang `/notes`
- [ ] Component `NoteCard` với thumbnails
- [ ] Component `ImageLightbox`
- [ ] Component `ImageUploader`
- [ ] Form tạo ghi chú mới
- [ ] Search bar + kết quả
- [ ] Infinite scroll hoặc pagination

### Phase 3: Chat Integration
- [ ] Thêm nút upload ảnh vào Chat input
- [ ] Preview ảnh trước khi gửi
- [ ] Gửi ảnh + text → backend tự lưu note
- [ ] Hiển thị ảnh trong chat history

### Phase 4: Polish
- [ ] Loading states / skeletons
- [ ] Error handling UI
- [ ] Responsive design (mobile)
- [ ] Accessibility (a11y)

---

## ⚙️ Cấu hình

### Environment Variables

```env
# .env (Backend)
UPLOADS_DIR=/home/itcaohung/AI NEW/uploads
MAX_UPLOAD_SIZE_MB=10
THUMBNAIL_SIZE=200

# .env.local (Frontend)
NEXT_PUBLIC_API_URL=https://ai.oshima.vn/api
```

### Nginx config (cho file serving)

```nginx
# Thêm vào nginx-ai.oshima.vn.conf
location /api/notes/files/ {
    alias /home/itcaohung/AI NEW/uploads/notes/;
    expires 1d;
    add_header Cache-Control "public, immutable";
}
```

---

## 🔒 Bảo mật

1. **Validate file types**: Chỉ cho phép image/*, pdf, docx
2. **Scan malware**: (optional) ClamAV integration
3. **User isolation**: Chỉ truy cập files của chính mình
4. **Rate limiting**: Max 10 uploads/phút/user
5. **Size limiting**: Max 10MB/file, max 5 files/note

---

## 📝 Ghi chú kỹ thuật

### Thumbnail Generation (Pillow)

```python
from PIL import Image

def create_thumbnail(input_path: str, output_path: str, size: int = 200):
    with Image.open(input_path) as img:
        img.thumbnail((size, size), Image.Resampling.LANCZOS)
        img.save(output_path, quality=85, optimize=True)
```

### Multipart Upload (FastAPI)

```python
from fastapi import File, UploadFile, Form
from typing import List

@app.post("/api/notes/create-with-files")
async def create_note_with_files(
    content: str = Form(...),
    user_email: str = Form(...),
    files: List[UploadFile] = File(default=[])
):
    # Process files...
```

---

*Tạo: 2025-12-27 | Cập nhật: 2025-12-27*
