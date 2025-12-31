# AI Assistant - Next.js Frontend

Frontend cho hệ thống AI Assistant Oshima, sử dụng Next.js 16 và NextAuth để xác thực qua OCRM OAuth2.

## 🌐 Domain

- **Production**: https://ai.oshima.vn
- **Port**: 3002

## 🚀 Cài đặt và Chạy

```bash
# Cài đặt dependencies
npm install

# Chạy development server
npm run dev

# Build production
npm run build

# Chạy production server
PORT=3002 npm run start
```

## 📁 Cấu trúc thư mục

```
NextJS/
├── src/
│   ├── app/                    # Next.js App Router
│   │   ├── api/auth/          # NextAuth API routes
│   │   ├── chat/              # Trang chat AI
│   │   ├── login/             # Trang đăng nhập
│   │   ├── tasks/             # Trang quản lý công việc
│   │   ├── layout.tsx         # Root layout
│   │   ├── page.tsx           # Trang chủ (redirect)
│   │   └── providers.tsx      # NextAuth provider
│   │
│   ├── lib/
│   │   └── auth/
│   │       ├── ocrm-provider.ts    # OCRM OAuth2 Provider
│   │       └── auth.ts             # NextAuth config
│   │
│   └── types/                 # TypeScript types
│
├── public/                    # Static files
├── .env.local                 # Environment variables (SECRET!)
├── nginx-ai.oshima.vn.conf   # Nginx config mẫu
└── package.json
```

## 🔐 OAuth2 Authentication

Hệ thống sử dụng OCRM (Frappe) OAuth2 để xác thực:

### Flow

1. User truy cập → Redirect đến `/login`
2. Auto-trigger OAuth2 flow đến OCRM
3. Nếu đã login OCRM → Auto-approve và redirect về
4. Nếu chưa login → Hiện form đăng nhập OCRM
5. Sau khi đăng nhập → Redirect về `/chat`

### Cấu hình Provider

File: `src/lib/auth/ocrm-provider.ts`

```typescript
// Key configurations:
client: {
    token_endpoint_auth_method: "client_secret_post", // Frappe yêu cầu credentials trong body
},
scope: "all",           // Không dùng "openid" để tránh id_token
idToken: false,         // Disable ID token validation
checks: ["state"],      // Chỉ check state, không check nonce
```

### Environment Variables

File: `.env.local`

```env
NEXTAUTH_URL=https://ai.oshima.vn
NEXTAUTH_SECRET=<random-secret>

OCRM_CLIENT_ID=<ocrm-client-id>
OCRM_CLIENT_SECRET=<ocrm-client-secret>

NEXT_PUBLIC_API_URL=https://ai.oshima.vn/api
```

## 📄 Các trang chính

### 1. Trang chủ (`/`)
- Kiểm tra session
- Redirect đến `/chat` nếu đã login
- Redirect đến `/login` nếu chưa login

### 2. Trang Login (`/login`)
- Auto-trigger OAuth2 nếu chưa login
- Hiển thị loading khi đang xác thực
- Fallback button nếu auto-login fail

### 3. Trang Chat (`/chat`)
- Giao diện chat với AI
- Protected route (yêu cầu đăng nhập)

### 4. Trang Tasks (`/tasks`)
- Quản lý công việc
- Protected route (yêu cầu đăng nhập)

## 🔧 Nginx Configuration

Nginx proxy cấu hình trong `/etc/nginx/sites-enabled/oshima-ai`:

```nginx
server {
    listen 443 ssl;
    server_name ai.oshima.vn;
    
    # Next.js frontend
    location / {
        proxy_pass http://127.0.0.1:3002;
        # ... headers
    }
    
    # FastAPI backend
    location /api/ {
        proxy_pass http://127.0.0.1:9001/;
        # ... headers
    }
}
```

## ⚠️ Troubleshooting

### Lỗi "Lỗi xác thực"

**Nguyên nhân có thể**:
1. OCRM/Frappe dùng HS256 nhưng NextAuth expect RS256 → Fixed với `idToken: false`
2. OCRM trả về id_token khi có scope "openid" → Fixed với `scope: "all"`
3. Credentials không được gửi đúng cách → Fixed với `token_endpoint_auth_method: "client_secret_post"`

### Lỗi 502 Bad Gateway

- Kiểm tra Next.js đang chạy: `ss -tlnp | grep 3002`
- Kiểm tra Nginx config trỏ đúng port

### Restart Next.js

```bash
pkill -f "next-server.*3002"
cd "/home/itcaohung/AI NEW/NextJS"
PORT=3002 nohup npm run start > /tmp/nextjs-ai.log 2>&1 &
```

## 📅 Changelog

| Ngày | Thay đổi |
|------|----------|
| 2025-12-27 | Di chuyển từ `frontend/` sang `NextJS/` |
| 2025-12-27 | Fix OAuth2: scope "all" thay vì "all openid" |
| 2025-12-27 | Fix OAuth2: idToken=false, checks=["state"] |
| 2025-12-27 | Fix OAuth2: token_endpoint_auth_method="client_secret_post" |
