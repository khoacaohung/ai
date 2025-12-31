# Environment Variables cho AI Assistant Frontend

## Cách cấu hình:
1. Copy nội dung này vào file `.env.local` trong thư mục frontend
2. Điền các giá trị thực

## Nội dung file .env.local:

```env
# NextAuth - Domain ai.oshima.vn
NEXTAUTH_URL=https://ai.oshima.vn
NEXTAUTH_SECRET=your-secret-key-here-generate-with-openssl-rand-base64-32

# OCRM OAuth2
OCRM_CLIENT_ID=your-ocrm-client-id
OCRM_CLIENT_SECRET=your-ocrm-client-secret

# API Server (FastAPI backend - cùng domain hoặc riêng)
NEXT_PUBLIC_API_URL=https://ai.oshima.vn/api
```

## Tạo NEXTAUTH_SECRET:
```bash
openssl rand -base64 32
```

## Tạo OAuth Client trong OCRM:
1. Vào OCRM > Setup > Integrations > OAuth Client
2. Tạo mới với:
   - App Name: AI Assistant
   - **Redirect URIs**: `https://ai.oshima.vn/api/auth/callback/ocrm`
   - Scopes: all, openid
3. Copy Client ID và Client Secret

## Cấu hình Nginx (ai.oshima.vn)

```nginx
server {
    listen 443 ssl;
    server_name ai.oshima.vn;

    ssl_certificate /etc/letsencrypt/live/ai.oshima.vn/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/ai.oshima.vn/privkey.pem;

    # Next.js Frontend
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }

    # FastAPI Backend (proxy /api to port 9001)
    location /api {
        proxy_pass http://127.0.0.1:9001;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # SSE/Streaming support
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 86400;
    }
}
```
