# Hướng dẫn cấu hình Nginx cho ai.oshima.vn

## Tóm tắt thay đổi

- **Chainlit UI**: Chạy trên port **8003** → Truy cập qua `ai.oshima.vn`
- **API Server**: Chạy trên port **8002** → Truy cập qua `ai.oshima.vn/api`

## Các file đã được cập nhật

1. `api_server.py` - Port đổi từ 8000 → 8002
2. `run_chainlit.sh` - Port đổi từ 8000 → 8003
3. `app.py` - Cập nhật API endpoint từ 8001 → 8002
4. Tất cả file JSX trong `public/elements/` - Đổi từ `http://localhost:8001/api` → `/api`
5. `setup_ubuntu.sh` - Cập nhật port mặc định

## Cài đặt Nginx

### 1. Copy file cấu hình vào nginx

```bash
sudo cp nginx_ai_oshima.conf /etc/nginx/sites-available/ai.oshima.vn
sudo ln -s /etc/nginx/sites-available/ai.oshima.vn /etc/nginx/sites-enabled/
```

### 2. Kiểm tra cấu hình nginx

```bash
sudo nginx -t
```

### 3. Reload nginx

```bash
sudo systemctl reload nginx
```

### 4. Kiểm tra DNS

Đảm bảo domain `ai.oshima.vn` đã trỏ về IP server của bạn.

## Khởi động services

### Khởi động Chainlit (port 8003)

```bash
./run_chainlit.sh
# hoặc
chainlit run app.py --host 0.0.0.0 --port 8003
```

### Khởi động API Server (port 8002)

```bash
./run_api.sh
# hoặc
python api_server.py
```

## Kiểm tra

- Chainlit UI: http://ai.oshima.vn
- API Server: http://ai.oshima.vn/api
- API Docs: http://ai.oshima.vn/api/docs

## Lưu ý

- Đảm bảo firewall cho phép port 80 (HTTP) và 443 (HTTPS nếu dùng SSL)
- Nếu dùng SSL, cần cấu hình thêm SSL certificate trong nginx config
- Các file JSX đã được cập nhật để dùng relative path `/api` thay vì absolute URL

