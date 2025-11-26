# 🎯 HƯỚNG DẪN FIX LỖI HIỂN THỊ TIẾNG VIỆT

## ❓ Vấn đề

Khi chạy ứng dụng trên Windows PowerShell, tiếng Việt hiển thị lỗi:
```
âœ… [APScheduler] Sá»­ dá»¥ng PostgreSQL jobstore
ðŸ"Œ [PostgreSQL] Kiá»ƒm tra káº¿t ná»'i PostgreSQL...
```

Thay vì:
```
✅ [APScheduler] Sử dụng PostgreSQL jobstore
📌 [PostgreSQL] Kiểm tra kết nối PostgreSQL...
```

## ✅ Giải pháp

### Cách 1: Dùng Script Khởi Động (KHUYẾN NGHỊ)

Thay vì chạy trực tiếp, hãy dùng script đã cấu hình UTF-8:

#### Chỉ chạy Chainlit UI:
```powershell
.\start_utf8.ps1
```

#### Chỉ chạy API Server:
```powershell
.\start_api_utf8.ps1
```

#### Chạy cả hai (API + UI):
```powershell
.\start_both_utf8.ps1
```

### Cách 2: Set UTF-8 Thủ Công

Nếu muốn chạy thủ công, thêm các dòng này trước khi chạy:

```powershell
# Set console code page
chcp 65001

# Set PowerShell encoding
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"

# Activate venv và chạy
.\venv311\Scripts\Activate.ps1
chainlit run app_notes.py --port 8000
```

### Cách 3: Cấu Hình PowerShell Profile (Vĩnh viễn)

Thêm vào PowerShell profile để tự động set UTF-8 mỗi khi mở terminal:

```powershell
# Mở profile
notepad $PROFILE

# Thêm vào cuối file:
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
```

### Cách 4: Sử dụng sitecustomize.py

File `sitecustomize.py` đã được tạo trong project sẽ tự động load khi Python khởi động.

Để kích hoạt:
```powershell
# Set PYTHONPATH để Python tìm thấy sitecustomize.py
$env:PYTHONPATH = "I:\AI"
```

Hoặc thêm vào `.env`:
```
PYTHONPATH=I:\AI
```

## 🧪 Kiểm Tra

Test xem UTF-8 đã hoạt động:

```powershell
chcp 65001
python -c "print('✅ Test: Tiếng Việt - Công việc, Ghi chú, Đặc điểm')"
```

Kết quả đúng:
```
✅ Test: Tiếng Việt - Công việc, Ghi chú, Đặc điểm
```

## 📝 Giải Thích

### Tại sao bị lỗi?

1. **PowerShell mặc định dùng code page 1252** (Windows-1252)
2. **Python output UTF-8** nhưng console hiểu nhầm là Windows-1252
3. Kết quả: Ký tự bị decode sai → hiển thị lỗi

### Giải pháp làm gì?

1. **chcp 65001**: Đổi console sang UTF-8 code page
2. **PYTHONIOENCODING=utf-8**: Bắt Python dùng UTF-8 cho I/O
3. **sitecustomize.py**: Wrap stdout/stderr với UTF-8 encoder
4. **Script .ps1**: Tự động hóa tất cả các bước trên

## ⚠️ Lưu Ý

### Font chữ terminal

Nếu vẫn thấy ký tự lỗi, kiểm tra font terminal:

1. Right-click thanh tiêu đề PowerShell → **Properties**
2. Tab **Font** → Chọn **Consolas** hoặc **Cascadia Code**
3. ✅ Apply

### VS Code Terminal

Nếu dùng VS Code terminal, thêm vào `settings.json`:

```json
{
  "terminal.integrated.defaultProfile.windows": "PowerShell",
  "terminal.integrated.profiles.windows": {
    "PowerShell": {
      "source": "PowerShell",
      "args": ["-NoExit", "-Command", "chcp 65001"]
    }
  }
}
```

### Windows Terminal

Nếu dùng Windows Terminal, mở Settings → Profile → Advanced:
- Set **Text encoding** = **UTF-8**

## 🎉 Kết Quả

Sau khi áp dụng, console sẽ hiển thị đẹp:

```
✅ [APScheduler] Sử dụng PostgreSQL jobstore
🔧 [PostgreSQL DataLayer] Initializing...
✅ [PostgreSQL] Connection pool đã khởi tạo (min=10, max=200)
✅ [PostgreSQL DataLayer] Database initialized
✅ [DataLayer] Sử dụng PostgreSQL
🌐 [Embeddings] Sử dụng OpenAI Embeddings (API)
📌 [PostgreSQL] Kiểm tra kết nối PostgreSQL...
✅ [PostgreSQL] Kết nối thành công
✅ [PostgreSQL] Sử dụng pgvector extension
🤖 [Global Setup] Khởi tạo môi trường...
```

## 🔗 Liên Quan

- `FIX_FONT_CHU_EMBEDDING_SUMMARY.md` - Fix UTF-8 trong code
- Tài liệu này - Fix UTF-8 trong console/terminal

**Ngày tạo:** 21/11/2025
