# SECURITY FIXES - AI NEW (FastAPI + NextJS)

**Ngày cập nhật:** 2025-12-27  
**Áp dụng cho:** NextJS (3002) + FastAPI api_server.py (9001)

---

## 🏗️ Kiến trúc hiện tại

```
Browser → Nginx (ai.oshima.vn:443)
              │
              ├── /* → NextJS (3002) ← NextAuth (OAuth2)
              │
              └── /api/* → FastAPI (9001)
```

---

## 📊 Phân tích Security - Áp dụng hay Bỏ?

| Fix | Nội dung | Bravo Flask | AI NEW | Cần làm? |
|-----|----------|-------------|--------|----------|
| **#1** | Hardcoded Secrets → Env | ✅ Done | ✅ Đã có `.env.local` | ❌ Bỏ |
| **#2** | CSRF Protection | Flask-WTF | NextAuth có sẵn | ❌ Bỏ |
| **#3** | Rate Limiting | Flask-Limiter | **FastAPI cần** | ✅ LÀM |
| **#4** | Session Security | Flask | NextAuth JWT 30d | ⚠️ Xem xét |
| **#5** | Auth Bypass Fix | Flask | NextAuth | ❌ Bỏ |
| **#6** | Input Validation | Marshmallow | **Pydantic có sẵn** | ❌ Bỏ |
| **#7** | Security Headers | Flask | **NextJS + Nginx** | ✅ LÀM |
| **#8** | Audit Logging | Flask | **FastAPI cần** | ✅ LÀM |

---

## ✅ KHÔNG CẦN LÀM (Đã có sẵn)

### 1. Secrets Management ❌
- NextJS: `.env.local` đã có `OCRM_CLIENT_SECRET`, `NEXTAUTH_SECRET`
- FastAPI: đang dùng env variables

### 2. CSRF Protection ❌
- NextAuth tự động xử lý CSRF cho OAuth2 flow
- API calls dùng JWT token thay vì session cookie

### 3. Input Validation ❌
- FastAPI dùng Pydantic schemas (tự động validate)
- Đã có các Request models: `ChatRequest`, `NoteCreateRequest`, etc.

---

## 🔧 CẦN LÀM

### 1. Rate Limiting cho FastAPI ✅
**Mức độ:** 🔴 HIGH  
**File:** `/home/itcaohung/AI NEW/api_server.py`

**Tasks:**
- [ ] Install `slowapi` (rate limiter cho FastAPI)
- [ ] Thêm rate limit cho `/chat` (10 requests/minute)
- [ ] Thêm rate limit cho `/api/notes/create` (20/minute)
- [ ] Thêm rate limit cho `/api/create-task` (10/minute)

**Code mẫu:**
```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.post("/chat")
@limiter.limit("10/minute")
async def chat_endpoint(request: Request, body: ChatRequest):
    ...
```

---

### 2. Security Headers (Nginx + NextJS) ✅
**Mức độ:** 🟡 MEDIUM  
**Files:** 
- `/etc/nginx/sites-enabled/oshima-ai`
- `/home/itcaohung/AI NEW/NextJS/next.config.ts`

**Tasks:**
- [ ] Thêm headers trong Nginx:
  ```nginx
  add_header X-Frame-Options "DENY" always;
  add_header X-Content-Type-Options "nosniff" always;
  add_header X-XSS-Protection "1; mode=block" always;
  add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
  ```

- [ ] Thêm headers trong NextJS:
  ```typescript
  // next.config.ts
  const nextConfig = {
    async headers() {
      return [
        {
          source: '/(.*)',
          headers: [
            { key: 'X-Frame-Options', value: 'DENY' },
            { key: 'X-Content-Type-Options', value: 'nosniff' },
          ],
        },
      ]
    },
  }
  ```

---

### 3. Audit Logging cho FastAPI ✅
**Mức độ:** 🟡 MEDIUM  
**File:** `/home/itcaohung/AI NEW/api_server.py`

**Tasks:**
- [ ] Log các actions quan trọng:
  - Login attempts (từ NextAuth callback)
  - Task create/update/delete
  - Note create/delete
  - Chat requests (user_email, timestamp)

- [ ] Format log với thông tin:
  ```
  [AUDIT] 2025-12-27 17:00:00 | user@email.com | CREATE_TASK | task_id=123 | success
  ```

---

### 4. Session/JWT Security ⚠️
**Mức độ:** 🟡 MEDIUM  
**File:** `/home/itcaohung/AI NEW/NextJS/src/app/api/auth/[...nextauth]/route.ts`

**Xem xét:**
- Hiện tại: `maxAge: 30 * 24 * 60 * 60` (30 ngày)
- Đề xuất: Giảm xuống 8 giờ cho môi trường enterprise

**Quyết định:** ⏸️ Chờ user confirm vì ảnh hưởng UX

---

## 📋 Priority Order

1. **Rate Limiting** (HIGH) - Ngăn abuse API
2. **Security Headers** (MEDIUM) - Nginx + NextJS
3. **Audit Logging** (MEDIUM) - Theo dõi hoạt động

---

## 📝 Checklist

- [x] Rate Limiting cho FastAPI (`/chat` 60/phút **per user**, không phải per IP)
- [x] Security Headers trong Nginx (HSTS đã có sẵn)
- [x] Security Headers trong NextJS
- [x] Audit Logging (file: `/home/itcaohung/AI NEW/logs/audit.log`)
- [ ] (Optional) Giảm session lifetime

---

**Last updated:** 2025-12-27 17:50
