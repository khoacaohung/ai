# OSHIMA AI - Deployment Guide

## 🌐 Domain Configuration
**Domain**: https://ai.oshima.vn

## 📦 System Components

### 1. Application Stack
- **Frontend**: Chainlit UI (Port 8000)
- **Backend**: Flask API (Port 8001)
- **Database**: PostgreSQL 17 with pgvector
- **Embeddings**: BGE-M3 (1024 dimensions)
- **Web Server**: Nginx (Reverse Proxy)

### 2. Services
- `oshima-ai.service` - Chainlit UI
- `oshima-ai-api.service` - Flask API
- Auto-start enabled on boot

## 🚀 Management Commands

### Start Services
```bash
./manage.sh start
# hoặc
sudo systemctl start oshima-ai
sudo systemctl start oshima-ai-api
```

### Stop Services
```bash
./manage.sh stop
# hoặc
sudo systemctl stop oshima-ai
sudo systemctl stop oshima-ai-api
```

### Restart Services
```bash
./manage.sh restart
```

### Check Status
```bash
./manage.sh status
```

### View Logs
```bash
./manage.sh logs

# Hoặc theo dõi real-time
tail -f /var/log/oshima-ai/app.log
tail -f /var/log/oshima-ai/api.log
```

### Enable/Disable Auto-start
```bash
./manage.sh enable    # Bật tự động khởi động
./manage.sh disable   # Tắt tự động khởi động
```

## 🔧 Configuration Files

### Nginx
- Config: `/etc/nginx/sites-available/oshima-ai`
- Enabled: `/etc/nginx/sites-enabled/oshima-ai`
- Reload: `sudo systemctl reload nginx`

### Systemd Services
- Chainlit: `/etc/systemd/system/oshima-ai.service`
- API: `/etc/systemd/system/oshima-ai-api.service`
- Reload: `sudo systemctl daemon-reload`

### Environment Variables
- File: `/home/itcaohung/AI NEW/.env`
- Contains: API keys, database config, domain settings

## 📊 Access Points

- **Main UI**: https://ai.oshima.vn
- **API Endpoint**: https://ai.oshima.vn/api
- **WebSocket**: wss://ai.oshima.vn/ws

## 🔐 SSL Certificate (Let's Encrypt)

### Install Certbot
```bash
sudo apt install certbot python3-certbot-nginx
```

### Get Certificate
```bash
sudo certbot --nginx -d ai.oshima.vn
```

### Auto-renewal (already configured)
```bash
sudo certbot renew --dry-run
```

## 🗄️ Database Management

### Connect to PostgreSQL
```bash
psql -U oshima_user -d oshima_ai
```

### Backup Database
```bash
pg_dump -U oshima_user oshima_ai > backup_$(date +%Y%m%d).sql
```

### Restore Database
```bash
psql -U oshima_user oshima_ai < backup_20241124.sql
```

## 🔄 Update Application

### Pull Latest Code
```bash
cd "/home/itcaohung/AI NEW"
git pull  # nếu dùng git

# Hoặc copy code mới vào
```

### Update Dependencies
```bash
source .venv311/bin/activate
pip install -r requirements.txt --upgrade
```

### Restart Services
```bash
./manage.sh restart
```

## 📈 Monitoring

### System Resources
```bash
htop
# hoặc
top
```

### Disk Space
```bash
df -h
```

### Service Logs
```bash
journalctl -u oshima-ai -f
journalctl -u oshima-ai-api -f
```

### Nginx Logs
```bash
tail -f /var/log/nginx/oshima-ai-access.log
tail -f /var/log/nginx/oshima-ai-error.log
```

## 🛠️ Troubleshooting

### Service Won't Start
```bash
# Check status
sudo systemctl status oshima-ai

# Check logs
journalctl -xe -u oshima-ai

# Check application logs
tail -100 /var/log/oshima-ai/error.log
```

### Port Already in Use
```bash
# Find process using port
sudo lsof -i :8000
sudo lsof -i :8001

# Kill process
sudo kill -9 <PID>
```

### Database Connection Issues
```bash
# Check PostgreSQL status
sudo systemctl status postgresql

# Restart PostgreSQL
sudo systemctl restart postgresql

# Check connection
psql -U oshima_user -d oshima_ai -c "SELECT 1;"
```

### Nginx Issues
```bash
# Test config
sudo nginx -t

# Reload
sudo systemctl reload nginx

# Restart
sudo systemctl restart nginx
```

## 🔥 Performance Tuning

### PostgreSQL
```sql
-- Check active connections
SELECT count(*) FROM pg_stat_activity;

-- Check database size
SELECT pg_size_pretty(pg_database_size('oshima_ai'));

-- Vacuum database
VACUUM ANALYZE;
```

### Nginx Cache (optional)
Add to nginx config:
```nginx
proxy_cache_path /var/cache/nginx levels=1:2 keys_zone=my_cache:10m max_size=1g;
```

## 📝 Important Notes

1. **Environment Variables**: Always update `.env` before starting services
2. **OpenAI API Key**: Required for LLM features
3. **BGE-M3 Model**: Downloaded automatically on first run (~2GB)
4. **Firewall**: Ensure ports 80, 443 are open
5. **DNS**: Point `ai.oshima.vn` to server IP

## 🆘 Support

### Log Locations
- Application: `/var/log/oshima-ai/`
- Nginx: `/var/log/nginx/`
- PostgreSQL: `/var/log/postgresql/`
- System: `journalctl`

### Quick Health Check
```bash
# All-in-one health check
./manage.sh status && curl -I http://localhost:8000 && psql -U oshima_user -d oshima_ai -c "SELECT 1;"
```
