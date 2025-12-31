# Kiến trúc Next.js AI Assistant

## Tổng quan kiến trúc

```
┌─────────────────────────────────────────────────────────────────┐
│                        Browser                                   │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Nginx (443)                               │
│                    ai.oshima.vn                                  │
└─────────────────────────────────────────────────────────────────┘
          │                                    │
          │ /*, /_next/*                       │ /api/*
          ▼                                    ▼
┌──────────────────────┐          ┌──────────────────────┐
│   Next.js (3002)     │          │   FastAPI (9001)     │
│   - Pages            │          │   - Chat API         │
│   - Auth             │          │   - Tasks API        │
│   - Static files     │          │   - Notes API        │
└──────────────────────┘          └──────────────────────┘
          │
          │ OAuth2
          ▼
┌──────────────────────┐
│   OCRM (Frappe)      │
│   ocrm.oshima.vn     │
│   - User Auth        │
│   - Roles            │
└──────────────────────┘
```

## Components

### 1. Next.js Frontend (Port 3002)

**Công nghệ:**
- Next.js 16 (App Router)
- TypeScript
- NextAuth.js (Authentication)
- Tailwind CSS

**App Router Pages:**

| Route | File | Mô tả |
|-------|------|-------|
| `/` | `app/page.tsx` | Redirect trang chủ |
| `/login` | `app/login/page.tsx` | Trang đăng nhập OAuth2 |
| `/chat` | `app/chat/page.tsx` | Chat với AI |
| `/tasks` | `app/tasks/page.tsx` | Quản lý công việc |
| `/api/auth/*` | `app/api/auth/[...nextauth]/route.ts` | NextAuth endpoints |

### 2. FastAPI Backend (Port 9001)

Nằm ở `/home/itcaohung/AI NEW/` (thư mục gốc), phục vụ các API:

- Chat API với Chainlit/Ollama
- Tasks API
- Notes API

### 3. OCRM OAuth2

**Endpoints:**
- Authorize: `https://ocrm.oshima.vn/api/method/frappe.integrations.oauth2.authorize`
- Token: `https://ocrm.oshima.vn/api/method/frappe.integrations.oauth2.get_token`
- Userinfo: `https://ocrm.oshima.vn/api/method/frappe.integrations.oauth2.openid_profile`

**Lưu ý quan trọng:**
- Frappe OAuth2 yêu cầu `client_secret_post` (credentials trong body)
- Không dùng scope `openid` để tránh id_token
- Frappe dùng HS256, không dùng RS256

## Authentication Flow

```
┌────────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐
│   User     │     │  Next.js   │     │  NextAuth  │     │   OCRM     │
└─────┬──────┘     └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
      │                  │                  │                  │
      │  1. Truy cập     │                  │                  │
      │─────────────────▶│                  │                  │
      │                  │                  │                  │
      │                  │ 2. Check session │                  │
      │                  │─────────────────▶│                  │
      │                  │                  │                  │
      │  3. Redirect     │                  │                  │
      │◀─────────────────│                  │                  │
      │                  │                  │                  │
      │  4. OAuth2 authorize               │                  │
      │────────────────────────────────────────────────────────▶
      │                  │                  │                  │
      │  5. Login form (nếu chưa login)    │                  │
      │◀────────────────────────────────────────────────────────
      │                  │                  │                  │
      │  6. Callback với code              │                  │
      │─────────────────▶│                  │                  │
      │                  │                  │                  │
      │                  │ 7. Exchange code │                  │
      │                  │─────────────────▶│  8. Get token   │
      │                  │                  │─────────────────▶│
      │                  │                  │                  │
      │                  │                  │  9. Token data   │
      │                  │                  │◀─────────────────│
      │                  │                  │                  │
      │                  │ 10. Create JWT   │                  │
      │                  │◀─────────────────│                  │
      │                  │                  │                  │
      │  11. Redirect /chat                 │                  │
      │◀─────────────────│                  │                  │
      │                  │                  │                  │
```

## Session Management

NextAuth sử dụng JWT strategy:

```typescript
session: {
    strategy: "jwt",
    maxAge: 30 * 24 * 60 * 60, // 30 ngày
}
```

JWT payload chứa:
- `accessToken`: OCRM access token
- `refreshToken`: OCRM refresh token
- `expiresAt`: Token expiry time
- `roles`: User roles từ OCRM

## File quan trọng

| File | Mô tả |
|------|-------|
| `src/app/providers.tsx` | SessionProvider wrapper |
| `src/app/api/auth/[...nextauth]/route.ts` | NextAuth config & routes |
| `src/lib/auth/ocrm-provider.ts` | OCRM OAuth2 provider |
| `.env.local` | Environment variables (SECRET!) |
| `nginx-ai.oshima.vn.conf` | Nginx config mẫu |

## So sánh với Bravo Dashboard

| Feature | Bravo (Flask) | AI Assistant (Next.js) |
|---------|--------------|------------------------|
| Framework | Flask + Jinja2 | Next.js App Router |
| Auth Library | Custom OAuth2 | NextAuth.js |
| Session Storage | Redis | JWT (Cookie) |
| SSO | Cookie-based | OAuth2 redirect |
| Rendering | Server-side | Hybrid (SSR/CSR) |
