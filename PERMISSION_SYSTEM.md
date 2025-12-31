# Hệ Thống Phân Quyền Dashboard (Permission System)

## Tổng Quan

Hệ thống phân quyền được thiết kế để kiểm soát quyền truy cập của user vào các trang và dữ liệu trên Dashboard, tích hợp với OCRM (https://ocrm.oshima.vn) thông qua OAuth2.

## Kiến Trúc

```
┌─────────────────────────────────────────────────────────────────┐
│                        User Request                              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     OCRM OAuth2 Login                           │
│  - Lấy access_token                                             │
│  - Lấy user info (email, roles)                                 │
│  - Lưu vào session                                              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Permission Manager                            │
│  - Check page permission (allowed_roles)                        │
│  - Check role overrides (see_all_data)                          │
│  - Get allowed records from OCRM                                │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Data Filter                                  │
│  - Filter theo danh sách allowed records                        │
│  - Chặn truy cập URL trực tiếp nếu không có quyền               │
└─────────────────────────────────────────────────────────────────┘
```

## Files Liên Quan

| File | Mô tả |
|------|-------|
| `config/page_permissions.json` | Cấu hình phân quyền các trang |
| `src/visualization/permission_manager.py` | Module xử lý logic permission |
| `src/visualization/dashboard_app.py` | Routes và API endpoints |
| `src/visualization/templates/access_denied.html` | Template trang không có quyền |

---

## 1. Cấu Hình Permission (`page_permissions.json`)

### 1.1. Cấu trúc Pages

```json
{
  "pages": {
    "/customer-debt": {
      "name": "Customer Debt Transaction",
      "description": "Quản lý công nợ khách hàng",
      "ocrm_doctype": "Customer",
      "filter_field": "customer_code",
      "link_field": "name",
      "permission_type": "read",
      "enabled": true,
      "require_login": true,
      "admin_only": false
    },
    "/invoice-viettel": {
      "name": "Viettel Invoice",
      "description": "Quản lý hóa đơn Viettel S-Invoice",
      "ocrm_doctype": null,
      "filter_field": null,
      "allowed_roles": [
        "Account Sales",
        "Account V3", 
        "Accounts Manager",
        "Accounts Tax",
        "System Manager"
      ]
    }
  }
}
```

### 1.2. Giải thích các field

| Field | Mô tả | Ví dụ |
|-------|-------|-------|
| `ocrm_doctype` | Doctype trong OCRM để kiểm tra quyền | `"Customer"`, `"Sales Order"` |
| `filter_field` | Field trong data để filter | `"customer_code"`, `"CustomerCode"` |
| `link_field` | Field trong OCRM doctype để match | `"name"` |
| `allowed_roles` | Danh sách roles được phép truy cập | `["Account Sales", "System Manager"]` |
| `admin_only` | Chỉ admin mới được xem | `true` / `false` |
| `require_login` | Yêu cầu đăng nhập | `true` / `false` |

### 1.3. Role Overrides

```json
{
  "role_overrides": {
    "see_all_data": ["System Manager"],
    "admin_pages": ["System Manager"]
  }
}
```

- **`see_all_data`**: Các role được phép xem TẤT CẢ dữ liệu, bỏ qua filter
- **`admin_pages`**: Các role được phép truy cập trang admin

---

## 2. Flow Kiểm Tra Permission

### 2.1. Khi User Truy Cập Trang

```
User truy cập /customer-debt
         │
         ▼
┌─────────────────────────┐
│  @login_required        │ ─── Chưa login ──▶ Redirect /login
└─────────────────────────┘
         │ Đã login
         ▼
┌─────────────────────────┐
│  check_page_permission  │ ─── Không có quyền ──▶ 403 Forbidden
└─────────────────────────┘
         │ Có quyền
         ▼
┌─────────────────────────┐
│  Render page            │
└─────────────────────────┘
```

### 2.2. Khi User Truy Cập URL Trực Tiếp Với Customer Code

```
User truy cập /customer-debt/CDGT01-0000039
         │
         ▼
┌─────────────────────────────────────────┐
│  get_user_allowed_customers()           │
│  - Gọi OCRM API với access_token        │
│  - Lấy danh sách Customer user có quyền │
└─────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│  Check: CDGT01-0000039 in allowed_list? │
└─────────────────────────────────────────┘
         │                    │
    Có trong list        Không có
         │                    │
         ▼                    ▼
┌──────────────┐    ┌─────────────────────┐
│ Render page  │    │ access_denied.html  │
└──────────────┘    │ - Thông báo lỗi     │
                    │ - Nút quay lại      │
                    └─────────────────────┘
```

### 2.3. Khi API Trả Về Data

```
API /api/customer-debt/customers
         │
         ▼
┌─────────────────────────────────────────┐
│  get_user_allowed_customers()           │
└─────────────────────────────────────────┘
         │
         ├── Return None ──▶ Xem tất cả (Admin/System Manager)
         │
         ├── Return [] ──▶ Không có quyền xem gì
         │
         └── Return ['A', 'B', 'C'] ──▶ Chỉ xem A, B, C
                    │
                    ▼
         ┌─────────────────────┐
         │ SQL WHERE IN (...)  │
         └─────────────────────┘
```

---

## 3. Các Trường Hợp Permission

### 3.1. Local Login (Admin)
```python
auth_source = 'local'
# → Xem tất cả, không filter
# → allowed_customers = None
```

### 3.2. OCRM Login với Role "System Manager"
```python
auth_source = 'ocrm_oauth2'
roles = ['System Manager', ...]
# → Có trong see_all_data
# → Xem tất cả, không filter
# → allowed_customers = None
```

### 3.3. OCRM Login với Role Thường (VD: Sales User)
```python
auth_source = 'ocrm_oauth2'
roles = ['Sales User', 'Employee', ...]
# → Không có trong see_all_data
# → Gọi OCRM API lấy danh sách Customer có quyền
# → allowed_customers = ['CDGT01-0000039', 'CDGT01-0000432', ...]
```

### 3.4. Trang Giới Hạn Theo Role (VD: /invoice-viettel)
```python
page_config = {
    "allowed_roles": ["Account Sales", "Account V3", "Accounts Manager", "Accounts Tax"]
}
# → Check user.roles có giao với allowed_roles không
# → Nếu không có role phù hợp → 403 Forbidden
```

---

## 4. Function Chính trong `permission_manager.py`

### 4.1. `get_user_data_filter(page_path)`

```python
def get_user_data_filter(page_path: str) -> Tuple[Optional[str], Optional[List[str]]]:
    """
    Lấy filter cho user trên 1 trang cụ thể
    
    Returns:
        (filter_field, allowed_values)
        - (None, None): Xem tất cả (admin)
        - ('customer_code', []): Không có quyền xem gì
        - ('customer_code', ['A', 'B']): Chỉ xem A, B
    """
```

**Logic kiểm tra theo thứ tự:**
1. Local auth → Return `(None, None)` (xem tất cả)
2. Role trong `see_all_data` → Return `(None, None)` (xem tất cả)
3. Không có page config → Return `(None, None)` (xem tất cả)
4. Không có `ocrm_doctype` → Return `(None, None)` (xem tất cả)
5. Gọi OCRM API lấy allowed records → Return `(filter_field, allowed_records)`

### 4.2. `get_user_allowed_records_from_ocrm(access_token, doctype, user_email)`

```python
def get_user_allowed_records_from_ocrm(access_token, doctype, user_email):
    """
    Gọi OCRM API để lấy danh sách records user có quyền
    
    API Call:
    POST https://ocrm.oshima.vn/api/method/frappe.client.get_list
    Headers: Authorization: Bearer {access_token}
    Body: {
        "doctype": "Customer",
        "fields": ["name"],
        "limit_page_length": 0
    }
    
    QUAN TRỌNG:
    - Phải dùng frappe.client.get_list (POST) - OCRM sẽ tự động filter theo permission
    - KHÔNG dùng /api/resource/Customer (GET) - endpoint này trả về TẤT CẢ records
    - Token expired sẽ tự động refresh
    
    Returns:
        List[str]: Danh sách record names, hoặc None nếu lỗi
    """
```

### 4.3. `user_has_role_override(user_roles, override_type)`

```python
def user_has_role_override(user_roles: List[str], override_type: str) -> bool:
    """
    Kiểm tra user có role được override không
    
    Args:
        user_roles: ['Sales User', 'Employee', ...]
        override_type: 'see_all_data' hoặc 'admin_pages'
    
    Returns:
        True nếu có ít nhất 1 role trong override list
    """
```

### 4.4. `check_page_permission(page_path)`

```python
def check_page_permission(page_path: str) -> Tuple[bool, str, dict]:
    """
    Kiểm tra user có quyền truy cập trang không
    
    Returns:
        (has_permission, message, page_config)
    """
```

---

## 5. Cách Thêm Permission Cho Trang Mới

### 5.1. Trang Filter Theo OCRM Doctype

```json
// config/page_permissions.json
{
  "pages": {
    "/my-new-page": {
      "name": "My New Page",
      "description": "Mô tả trang",
      "ocrm_doctype": "Customer",      // Doctype để check quyền
      "filter_field": "customer_code", // Field trong data để filter
      "link_field": "name",            // Field trong doctype
      "permission_type": "read",
      "enabled": true,
      "require_login": true,
      "admin_only": false
    }
  }
}
```

### 5.2. Trang Giới Hạn Theo Role

```json
{
  "pages": {
    "/admin-only-page": {
      "name": "Admin Only",
      "ocrm_doctype": null,
      "filter_field": null,
      "allowed_roles": ["System Manager", "Administrator"],
      "admin_only": false
    }
  }
}
```

### 5.3. Sử Dụng Trong Route

```python
@app.route('/my-new-page')
@app.route('/my-new-page/<customer>')
@login_required
def my_new_page(customer=None):
    # Kiểm tra quyền truy cập customer cụ thể
    if customer:
        allowed_customers = get_user_allowed_customers()
        
        if allowed_customers is not None and customer not in allowed_customers:
            return render_template('access_denied.html',
                                   message=f"Bạn không có quyền xem: {customer}",
                                   back_url=request.referrer or '/dashboard/my-new-page')
    
    return render_template('my_new_page.html')
```

---

## 6. API Endpoints Liên Quan

### 6.1. Check Permission

```
GET /api/permissions/check-page?path=/customer-debt

Response:
{
    "success": true,
    "has_permission": true,
    "message": "...",
    "page_config": {...},
    "data_filter": {
        "field": "customer_code",
        "values_count": 5,
        "is_filtered": true
    }
}
```

### 6.2. Get Allowed Records

```
GET /api/permissions/allowed-records?path=/customer-debt

Response:
{
    "success": true,
    "filter_field": "customer_code",
    "allowed_values": ["CDGT01-0000039", "CDGT01-0000432", ...],
    "is_admin": false,
    "see_all_data": false
}
```

---

## 7. Troubleshooting

### 7.1. User Xem Được Tất Cả Dữ Liệu

**Nguyên nhân có thể:**
1. User có role `System Manager` (trong `see_all_data`)
2. `auth_source` là `local`
3. Page config không có `ocrm_doctype` hoặc `filter_field`
4. OCRM API trả về lỗi → fallback xem tất cả

**Cách debug:**
```bash
# Xem log permission
tail -f /home/itcaohung/bravo/logs/dashboard.log | grep PERMISSION
```

### 7.2. User Không Xem Được Gì

**Nguyên nhân có thể:**
1. OCRM API trả về empty list (user không có quyền Customer nào trong OCRM)
2. Access token hết hạn và refresh token cũng hết hạn
3. OCRM server không phản hồi

**Cách fix:**
- Kiểm tra quyền của user trong OCRM
- User logout và login lại để lấy token mới (nếu refresh token cũng expired)
- Code đã có auto-refresh token khi 401

### 7.3. Token Expired (401 Unauthorized)

**Nguyên nhân:**
- OAuth2 access token có thời hạn (thường 1-2 giờ)
- Dashboard session vẫn còn nhưng token để gọi OCRM đã expired

**Giải pháp đã implement:**
- Code tự động refresh token khi nhận 401 từ OCRM
- Nếu refresh thất bại, user cần logout/login lại

### 7.4. Trang Bị 403 Forbidden

**Nguyên nhân:**
- Page có `allowed_roles` và user không có role phù hợp
- Page có `admin_only: true` và user không phải admin

**Cách fix:**
- Thêm role của user vào `allowed_roles` trong config
- Hoặc gán role phù hợp cho user trong OCRM

---

## 8. Session Persistence (Redis + Flask-Session)

Từ ngày 09/12/2025, hệ thống đã được cập nhật để **giữ session khi restart dashboard**:

### 8.1. Cơ Chế Mới

```
User Login (OAuth2 từ OCRM)
       │
       ▼
┌──────────────────────────────────────────┐
│ Session được lưu vào 2 nơi:              │
│ 1. Browser cookie (Session ID)           │
│ 2. Redis (Session data)                  │
└──────────────────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────────┐
│ Khi User Refresh/Reload Trang:           │
│ - Browser gửi Session ID (cookie)        │
│ - Flask đọc từ Redis nếu có              │
│ - User vẫn đăng nhập ✅                  │
└──────────────────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────────┐
│ Khi Dashboard Restart:                   │
│ - In-memory session bị mất (cũ)          │
│ - Nhưng Redis vẫn giữ dữ liệu             │
│ - User refresh page vẫn đăng nhập ✅     │
└──────────────────────────────────────────┘
```

### 8.2. Cấu Hình Redis

**Tệp cấu hình:** `src/visualization/dashboard_app.py`

```python
# Flask-Session config
app.config['SESSION_TYPE'] = 'redis'
app.config['SESSION_PERMANENT'] = True
app.config['SESSION_USE_SIGNER'] = True
app.config['SESSION_KEY_PREFIX'] = 'bravo:session:'
app.config['SESSION_REDIS'] = None  # Dùng default Redis (localhost:6379)
app.permanent_session_lifetime = timedelta(days=30)
```

- **TTL**: 30 ngày (cookie hết hạn trong 30 ngày)
- **Redis Key Format**: `bravo:session:{session_id}`
- **Storage**: Redis tự động xóa sau 30 ngày

### 8.3. WebView App (iOS/Android)

WebView app cũng được protect bởi session persistence:

```
WebView App Login (OAuth2 callback)
       │
       ▼
┌──────────────────────────────────────────┐
│ Tạo WebView Token:                       │
│ - Token lưu vào Redis (TTL 5 phút)       │
│ - Redirect về app với token trong URL    │
│ - Token format: bravo:webview:{token}    │
└──────────────────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────────┐
│ App Mở Lại:                              │
│ - Nếu có token trong URL → restore       │
│ - Token tìm kiếm trong Redis             │
│ - App vẫn đăng nhập ✅ (5 phút)          │
└──────────────────────────────────────────┘
```

### 8.4. Cách Kiểm Tra Session Trong Redis

```bash
# Xem số lượng session
redis-cli KEYS "bravo:session:*" | wc -l

# Xem chi tiết một session
redis-cli GET "bravo:session:{session_id}"

# Xem WebView tokens
redis-cli KEYS "bravo:webview:*" | wc -l

# Xóa tất cả session (nếu cần)
redis-cli EVAL "return redis.call('del', unpack(redis.call('keys', 'bravo:session:*')))" 0
```

### 8.5. Lợi Ích

| Trường Hợp | Trước | Sau |
|-----------|-------|-----|
| **Restart Dashboard** | User bị logout ❌ | User vẫn đăng nhập ✅ |
| **Refresh Trang** | Vẫn đăng nhập ✅ | Vẫn đăng nhập ✅ |
| **WebView Reload** | Phải login lại ❌ | WebView token 5p ✅ |
| **Logout Rồi Login** | Dùng token mới ✅ | Dùng token mới ✅ |
| **Token Expired** | Cần login lại ✅ | Tự refresh (nếu có) ✅ |

---

## 9. Session Variables

| Variable | Mô tả | Ví dụ |
|----------|-------|-------|
| `session['email']` | Email user | `wsam1@oshima.vn` |
| `session['auth_source']` | Nguồn đăng nhập | `'ocrm_oauth2'`, `'local'` |
| `session['roles']` | Danh sách roles | `['Sales User', 'Employee']` |
| `session['oauth2_access_token']` | Token để gọi OCRM API | `'xxx...'` |
| `session['is_admin']` | Có phải admin không | `True/False` |

---

## 10. Token Auto-Refresh

### 10.1. Cơ Chế Tự Động Refresh

Hệ thống giờ đây **tự động refresh token khi sắp hết hạn**:

```
Token được cấp (OCRM)
    ├─ Access token: 1 giờ (hoặc theo OCRM settings)
    └─ Refresh token: 30 ngày (hoặc theo OCRM settings)
         │
         ▼
    Khi user dùng dashboard (< 5 phút trước khi hết):
         │
         ├─ Call endpoint `/oauth/status` → Trigger proactive refresh
         ├─ Call OCRM API → Trigger proactive refresh
         └─ Login check → Trigger proactive refresh
         │
         ▼
    ✅ Token tự động refresh (không cần user hành động)
    ✅ User tiếp tục dùng bình thường
```

### 10.2. Các Điểm Trigger Refresh

| Điểm | Mô tả | Khi nào |
|-----|-------|---------|
| **Auto-refresh proactive** | Kiểm tra & refresh trước khi gọi API | < 5 phút trước hết hạn |
| **Status endpoint** | Frontend gọi `/oauth/status` định kỳ | Mỗi vài phút |
| **API call** | Trước mỗi `get_ocrm_api_data()` | Khi lấy dữ liệu từ OCRM |
| **401 response** | Khi OCRM trả về 401 Unauthorized | Token hết hạn bất ngờ |

### 10.3. Timeline

```
┌─ 0h: Login
│  Access token: valid 1 giờ (3600 giây)
│  Refresh token: valid 30 ngày
│
├─ 55 phút: Token còn 5 phút
│  ⚠️ Detect: time_left <= 5 * 60
│  🔄 Auto-refresh triggered
│  ✅ New access token: valid 1 giờ tính từ lúc này
│
├─ 1h 55p: Token lại còn 5 phút
│  🔄 Auto-refresh lại
│
└─ 30 ngày sau: Refresh token hết hạn
   ❌ Không thể refresh nữa
   👤 User phải login lại
```

### 10.4. Fallback Nếu Refresh Thất Bại

```python
# Nếu refresh_token cũng hết hạn hoặc lỗi:
# 1. Auto-refresh return False
# 2. API call nhận 401
# 3. Fallback: Tự động redirect /logout
# 4. User phải login lại
```

---

## 11. Changelog

| Ngày | Thay đổi |
|------|----------|
| 2025-12-15 | **FIX**: Sửa lỗi SSO auto-login không có OAuth2 token → Permission API trả về rỗng (xem mục 12) |
| 2025-12-15 | **NEW**: Thêm decorator `login_required_with_sso_oauth2` cho các trang cần permission |
| 2025-12-15 | **NEW**: Thêm loading page đẹp khi redirect OAuth2 |
| 2025-12-09 | **NEW**: Thêm auto-refresh token proactive (< 5 phút trước hết hạn) |
| 2025-12-09 | **NEW**: Lưu refresh_token expiry time vào session |
| 2025-12-09 | **NEW**: `/oauth/status` endpoint tự động refresh token nếu cần |
| 2025-12-09 | **NEW**: Thêm Flask-Session + Redis backend để session persist khi restart dashboard |
| 2025-12-09 | **NEW**: WebView tokens lưu vào Redis (thay vì in-memory dict) |
| 2025-12-09 | **FIX**: Giải quyết vấn đề bị logout khi restart dashboard (web + app) |
| 2025-12-07 | **FIX**: Đổi từ `/api/resource/Customer` sang `frappe.client.get_list` để OCRM filter đúng theo permission |
| 2025-12-07 | **ADD**: Auto-refresh token khi expired (401) |
| 2025-12-06 | Thêm kiểm tra quyền cho URL trực tiếp `/customer-debt/<customer>` |
| 2025-12-06 | Tạo template `access_denied.html` |
| 2025-12-06 | Sửa bug page_path không match với config (dùng `/customer-debt` thay vì `request.path`) |
| 2025-12-06 | Cập nhật `see_all_data` chỉ còn `System Manager` |
| 2025-12-06 | Thêm `allowed_roles` cho `/invoice-viettel` |

---

## 12. SSO vs OAuth2 Login - Vấn Đề và Giải Pháp (2025-12-15)

### 12.1. Vấn Đề

Khi user đã login vào OCRM (ocrm.oshima.vn) rồi truy cập Dashboard (agentsv2.oshima.vn/customer-debt-report), các **Permission API trả về rỗng** (tìm khách hàng, menu...).

Tuy nhiên, nếu user **chưa login OCRM** mà dùng nút "Login bằng OCRM" trên Dashboard thì mọi thứ hoạt động bình thường.

### 12.2. Nguyên Nhân Gốc

Có **2 luồng login khác nhau** với cách lưu session khác nhau:

#### Luồng 1: OAuth2 Login (Click "Login bằng OCRM") ✅ Đầy đủ dữ liệu

```
User → Click "Login bằng OCRM" → OAuth2 Authorize → OCRM Login Form
         → Callback với code → Exchange lấy token
         
Session sau khi login:
├── session['logged_in'] = True
├── session['oauth2_access_token'] = "xxx"  ✅ CÓ
├── session['oauth2_refresh_token'] = "yyy" ✅ CÓ  
├── session['roles'] = ['Sales User', ...]  ✅ CÓ (từ OCRM User doctype)
└── session['auth_source'] = 'ocrm_oauth2'
```

#### Luồng 2: SSO Auto-login (Đã có session OCRM) ❌ Thiếu dữ liệu

```
User đã login OCRM → Vào agentsv2.oshima.vn → sso_auto_login()
         → Validate sid cookie với OCRM API → Tạo session
         
Session sau khi login:
├── session['logged_in'] = True
├── session['oauth2_access_token'] = ???    ❌ KHÔNG CÓ
├── session['oauth2_refresh_token'] = ???   ❌ KHÔNG CÓ
├── session['roles'] = []                   ❌ RỖNG
└── session['auth_source'] = 'ocrm'
```

#### Tại sao Permission API fail?

Xem `permission_manager.py` line ~384:

```python
# Get allowed records from OCRM
access_token = session.get('oauth2_access_token')  # ← Không có!

if not access_token:
    return filter_field, []  # ← Trả về rỗng!
```

### 12.3. Giải Pháp

#### a) Decorator mới: `login_required_with_sso_oauth2`

File: [`src/visualization/ocrm_sso.py`](src/visualization/ocrm_sso.py)

```python
@login_required_with_sso_oauth2
def customer_debt_report_page():
    """Trang này cần OAuth2 token để lấy permission"""
    ...
```

Decorator này sẽ:
1. Check SSO session
2. Nếu có session nhưng **không có `oauth2_access_token`** → Redirect qua OAuth2 flow
3. OCRM sẽ **auto-approve** (vì user đã login) → Redirect về với token đầy đủ
4. User không cần nhấn gì, chỉ thấy loading ~1-2 giây

#### b) Loading Page đẹp

Thay vì redirect trực tiếp (trang trắng), hiển thị loading screen:

```python
def create_oauth2_redirect_page(redirect_url, message):
    """Tạo trang loading đẹp với spinner animation"""
    # HTML với spinner, auto redirect sau 500ms
```

### 12.4. Flow Mới Sau Khi Fix

```
User đã login OCRM → Vào /customer-debt-report
         │
         ▼
┌─────────────────────────────────────────────┐
│  @login_required_with_sso_oauth2            │
│  Check: có session nhưng thiếu oauth2_token │
└─────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────┐
│  Hiện loading page: "Đang xác thực..."      │
│  Auto redirect sau 500ms                     │
└─────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────┐
│  OAuth2 Authorize (OCRM auto-approve)       │
│  User đã login nên không cần nhập mật khẩu  │
└─────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────┐
│  Callback → Exchange code → Get token       │
│  Session có đầy đủ oauth2_access_token      │
└─────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────┐
│  Redirect về /customer-debt-report          │
│  Permission API hoạt động bình thường ✅    │
└─────────────────────────────────────────────┘
```

### 12.5. So Sánh Các Decorator

| Decorator | Use Case | OAuth2 Token Required? |
|-----------|----------|------------------------|
| `@login_required` | Trang chỉ cần login | ❌ Không |
| `@login_required_with_sso` | Trang hỗ trợ SSO auto-login | ❌ Không |
| `@login_required_with_sso_oauth2` | **Trang cần permission từ OCRM** | ✅ **Có** |
| `@admin_required` | Trang chỉ admin | ✅ Có |
| `@role_required(['Role'])` | Trang cần role cụ thể | ✅ Có |

### 12.6. Các Trang Cần Dùng `@login_required_with_sso_oauth2`

Bất kỳ trang nào gọi permission API hoặc cần filter data theo user:

- `/customer-debt-report` ✅ Đã sửa
- `/customer-debt`
- `/customer-debt/<customer>`
- Các trang có `ocrm_doctype` config trong `page_permissions.json`

### 12.7. Files Liên Quan

| File | Mô tả |
|------|-------|
| [`src/visualization/ocrm_sso.py`](src/visualization/ocrm_sso.py) | SSO module - chứa `sso_auto_login()`, `login_required_with_sso_oauth2` |
| [`src/visualization/ocrm_oauth2.py`](src/visualization/ocrm_oauth2.py) | OAuth2 module - chứa `get_oauth2_authorize_url()`, `exchange_code_for_token()` |
| [`src/visualization/permission_manager.py`](src/visualization/permission_manager.py) | Permission logic - cần `oauth2_access_token` để gọi OCRM API |
| [`src/visualization/dashboard_app.py`](src/visualization/dashboard_app.py) | Routes - import và sử dụng các decorator |
| [`config/page_permissions.json`](config/page_permissions.json) | Config trang nào cần check permission |

---

## 13. Logout Loop Fix (2025-12-15)

### 13.1. Vấn Đề

User phải **click Logout 2-3 lần** mới thực sự đăng xuất khỏi Dashboard.

### 13.2. Nguyên Nhân

1. Dashboard logout chỉ clear session của Dashboard
2. OCRM cookies (`sid`) là `HttpOnly` → **không thể xóa bằng JavaScript hoặc iframe cross-domain**
3. Khi user quay lại Dashboard, `sso_auto_login()` detect OCRM cookie còn valid → **auto-login lại**
4. User phải logout nhiều lần → vòng lặp vô tận

```
User Logout → Dashboard session cleared
      ↓
User vào Dashboard → sso_auto_login() check OCRM cookie
      ↓
OCRM cookie còn valid → Auto-login lại! ❌
      ↓
User phải logout lần nữa...
```

### 13.3. Giải Pháp

Thêm flag `_just_logged_out` vào session để **block SSO auto-login trong 5 phút** sau khi logout.

#### a) Sửa `sso_auto_login()` - Check logout flag

File: [`src/visualization/ocrm_sso.py`](src/visualization/ocrm_sso.py)

```python
def sso_auto_login(require_oauth2_token: bool = False):
    # Check if user just logged out (prevent auto-login loop)
    logout_time = session.get('_just_logged_out')
    if logout_time:
        if time.time() - logout_time < 300:  # 5 phút
            logger.info(f"SSO auto-login skipped: user just logged out")
            return None
        else:
            session.pop('_just_logged_out', None)  # Clear old flag
    
    # ... rest of function
```

#### b) Set flag khi logout

File: [`src/visualization/ocrm_oauth2.py`](src/visualization/ocrm_oauth2.py)

```python
@oauth2_bp.route('/logout')
def oauth2_logout():
    # ... revoke tokens ...
    session.clear()
    session['_just_logged_out'] = time.time()  # ← Set flag
    # ...
```

File: [`src/visualization/dashboard_app.py`](src/visualization/dashboard_app.py)

```python
@app.route('/logout')
def logout():
    # ...
    session.clear()
    session['_just_logged_out'] = time.time()  # ← Set flag cho tất cả logout paths
    # ...
```

### 13.4. Flow Mới Sau Khi Fix

```
User click Logout
      ↓
Session cleared + Set _just_logged_out = timestamp
      ↓
Redirect /login?local=1
      ↓
User navigate to /dashboard
      ↓
sso_auto_login() check: _just_logged_out < 5 phút?
      ↓ YES
Return None (skip auto-login) ✅
      ↓
Redirect to login page
```

**User bây giờ logout 1 lần là xong!**

### 13.5. Tại sao 5 phút?

- Đủ thời gian để user hoàn tất việc logout
- Nếu user muốn login lại sau 5 phút → SSO auto-login hoạt động bình thường
- Nếu user muốn login ngay → Dùng nút "Login bằng OCRM" (OAuth2 flow)

---

## 14. Redirect Loop Issue - Không Vào Được Dashboard Sau Login (2025-12-15)

### 14.1. Triệu Chứng

Sau khi login thành công vào OCRM, khi truy cập bất kỳ trang nào (ví dụ: `https://agentsv2.oshima.vn/dashboard`), hệ thống **redirect về trang login** (`https://agentsv2.oshima.vn/login?next=/`) và không thể truy cập được.

Hiện tượng này xảy ra ở **TẤT CẢ các trang**, không chỉ riêng dashboard.

### 14.2. Nguyên Nhân

Có 3 nguyên nhân chính gây ra vấn đề redirect loop:

#### a) Session Cookie Không Được Lưu/Gửi

**Nguyên nhân kỹ thuật:**
- Sau khi login thành công qua OAuth2, session được tạo trong Redis với `logged_in=True`
- Session cookie được gửi về browser với các cài đặt:
  ```python
  SESSION_COOKIE_SECURE = True    # Chỉ gửi qua HTTPS
  SESSION_COOKIE_HTTPONLY = True  # Không truy cập bằng JavaScript
  SESSION_COOKIE_SAMESITE = 'Lax' # Cho phép gửi trong same-site navigation
  ```
- **VẤN ĐỀ:** Browser không lưu cookie hoặc không gửi cookie trong request tiếp theo

**Nguyên nhân thực tế:**
1. **Browser settings**: User tắt cookies hoặc block third-party cookies
2. **Incognito/Private mode**: Một số browser xóa cookies khi đóng tab
3. **iOS Safari**: Có thể block cookies trong WebView hoặc cross-domain
4. **HTTPS/Domain mismatch**: Cookie domain không khớp với request domain

**Cách kiểm tra:**
```javascript
// Mở Browser Console (F12) và kiểm tra:
document.cookie  // Phải thấy session cookie (nếu không HttpOnly)

// Hoặc trong Network tab:
// 1. Reload trang /dashboard
// 2. Xem Request Headers → Phải có "Cookie: session=..."
// 3. Nếu không có → Cookie không được gửi
```

#### b) Session Bị Xóa Trong Redis

**Nguyên nhân:**
- Redis timeout/eviction policy xóa session data
- Redis service restart mà không có persistence
- Memory đầy, Redis evict old keys

**Cách kiểm tra:**
```bash
# Kiểm tra session trong Redis
redis-cli
> KEYS bravo:session:*
> GET bravo:session:<session_id>

# Nếu không có keys → Session bị mất
# Kiểm tra Redis memory
> INFO memory

# Kiểm tra eviction policy
> CONFIG GET maxmemory-policy
```

**Giải pháp:**
```bash
# Cấu hình Redis persistence
# File: /etc/redis/redis.conf
save 900 1      # Save after 900s if 1 key changed
save 300 10     # Save after 300s if 10 keys changed
save 60 10000   # Save after 60s if 10000 keys changed

# Set eviction policy (không xóa keys có TTL)
maxmemory-policy allkeys-lru

# Restart Redis
sudo systemctl restart redis
```

#### c) User Session Bị Invalidate Bởi OCRM Webhook

**Nguyên nhân:**
- OCRM gửi webhook khi user logout hoặc session expired
- Dashboard mark session as invalid
- Decorator `@login_required` check và force logout

**Cách kiểm tra:**
```bash
# Check logs
tail -f /home/itcaohung/bravo/logs/dashboard.log | grep -i "invalidated"

# Nếu thấy message:
# "User xxx@oshima.vn invalidated by OCRM webhook - logging out"
# → Đây là nguyên nhân
```

**Flow:**
```
User login → Session created in Redis
      ↓
OCRM webhook: /api/ocrm-webhook/invalidate-session
      ↓
Dashboard add email to _invalidated_users dict
      ↓
User access /dashboard → @login_required check
      ↓
is_user_invalidated() == True
      ↓
session.clear() + Redirect /login ❌
```

**Kiểm tra code:**

File: `src/visualization/dashboard_app.py` (Line 220)

```python
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'logged_in' not in session:
            return redirect(url_for('login', next=request.path))  # ← REDIRECT 1
        
        # Check if user was invalidated by OCRM webhook
        auth_source = session.get('auth_source', '')
        if auth_source in ['oauth2', 'ocrm_oauth2', 'ocrm_sso']:
            user_email = session.get('email', '')
            login_time = session.get('login_time', 0)
            
            if is_user_invalidated(user_email, login_time):  # ← REDIRECT 2
                logger.warning(f"User {user_email} invalidated - logging out")
                session.clear()
                flash('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.', 'warning')
                return redirect(url_for('login', next=request.path))
        
        return f(*args, **kwargs)
    return decorated_function
```

### 14.3. Debug Steps (Các Bước Kiểm Tra)

#### Step 1: Kiểm Tra Session Cookie

```javascript
// 1. Login thành công vào OCRM
// 2. Mở Browser Console (F12)
// 3. Chạy:
document.cookie

// Expected: Thấy "session=..." (nếu không HttpOnly)
// Nếu không thấy → Check Application tab → Cookies → agentsv2.oshima.vn

// 4. Click vào /dashboard
// 5. Mở Network tab, xem Request Headers của /dashboard request
// Expected: Có "Cookie: session=xxxxx"
```

**Nếu không có Cookie:**
- ✅ Check browser settings → Allow cookies
- ✅ Check domain: Cookie chỉ gửi cho `agentsv2.oshima.vn`
- ✅ Check HTTPS: `SESSION_COOKIE_SECURE=True` → Chỉ hoạt động trên HTTPS

#### Step 2: Kiểm Tra Session Trong Redis

```bash
# SSH vào server
cd /home/itcaohung/bravo

# Check Redis có chạy không
systemctl status redis

# Connect Redis
redis-cli

# List all sessions
KEYS bravo:session:*

# Example output:
# 1) "bravo:session:5f3a2c1b-8e4d-4a1f-9c2e-7b3a1d0e9f8c"
# 2) "bravo:session:a1b2c3d4-e5f6-7890-abcd-ef1234567890"

# Get session data
GET bravo:session:5f3a2c1b-8e4d-4a1f-9c2e-7b3a1d0e9f8c

# Expected: JSON string chứa logged_in, email, roles, etc.
# Nếu trống hoặc không tồn tại → Session bị mất
```

**Nếu Session Bị Mất:**
- ✅ Check Redis memory: `INFO memory`
- ✅ Check eviction policy: `CONFIG GET maxmemory-policy`
- ✅ Check Redis logs: `tail -f /var/log/redis/redis-server.log`
- ✅ Increase `maxmemory` nếu cần

#### Step 3: Kiểm Tra OAuth2 Callback

```bash
# Check logs ngay sau khi login
tail -f /home/itcaohung/bravo/logs/dashboard.log | grep -i "oauth_callback"

# Expected output:
# [OAUTH_CALLBACK] ========== CALLBACK STARTED ==========
# [OAUTH_CALLBACK] ✅ OAuth tokens stored in session for user: xxx@oshima.vn
# [OAUTH_CALLBACK] Session keys after storing tokens: ['logged_in', 'email', ...]
# [OAUTH_CALLBACK] Redirecting to: /dashboard (session cookie will persist)

# Nếu không thấy logs → OAuth2 callback không được gọi
# Nếu thấy logs nhưng vẫn bị redirect → Session cookie không persist
```

#### Step 4: Kiểm Tra User Invalidation

```bash
# Check xem user có bị invalidate không
tail -f /home/itcaohung/bravo/logs/dashboard.log | grep -i "invalidated"

# Nếu thấy:
# "User xxx@oshima.vn invalidated by OCRM webhook - logging out"
# → OCRM đã gửi webhook invalidate session
```

**Kiểm tra OCRM webhook:**
```bash
# Check webhook logs
tail -f /home/itcaohung/bravo/logs/dashboard.log | grep -i "webhook"

# Example:
# [WEBHOOK] Received invalidation for user: xxx@oshima.vn
# [WEBHOOK] Received global invalidation (all users)
```

### 14.4. Giải Pháp

#### Fix 1: Session Cookie Configuration

**Kiểm tra cấu hình hiện tại:**

File: `src/visualization/dashboard_app.py` (Line 128)

```python
app.config['SESSION_COOKIE_PATH'] = '/'  # Allow session across all paths
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  # Allow same-site navigation
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = True  # MUST be True for HTTPS
app.config['SESSION_TYPE'] = 'redis'
app.config['SESSION_PERMANENT'] = True
app.config['SESSION_USE_SIGNER'] = True  # Sign session cookie
app.config['SESSION_KEY_PREFIX'] = 'bravo:session:'  # Redis key prefix
```

**Cấu hình này đã ĐÚNG** - Không cần sửa nếu đang chạy trên HTTPS.

**Nếu test trên localhost (HTTP):**
```python
# TEMPORARY: Cho phép cookie trên HTTP (chỉ dùng cho dev)
app.config['SESSION_COOKIE_SECURE'] = False  # ONLY FOR LOCALHOST
```

#### Fix 2: Redis Persistence

**Cấu hình Redis lưu dữ liệu ra disk:**

```bash
# Edit Redis config
sudo nano /etc/redis/redis.conf

# Tìm và sửa:
save 900 1
save 300 10
save 60 10000

# Set memory policy
maxmemory-policy allkeys-lru
maxmemory 256mb  # Tăng nếu cần

# Restart Redis
sudo systemctl restart redis

# Verify config
redis-cli CONFIG GET save
redis-cli CONFIG GET maxmemory-policy
```

#### Fix 3: Debug Session Flow

**Thêm debug logging để track session:**

File: `src/visualization/dashboard_app.py` - Thêm middleware:

```python
@app.before_request
def log_session_state():
    """Debug: Log session state for all requests"""
    if request.path.startswith('/dashboard') or request.path.startswith('/api'):
        logger.info(f"[SESSION_DEBUG] {request.method} {request.path}")
        logger.info(f"[SESSION_DEBUG] logged_in={session.get('logged_in')}")
        logger.info(f"[SESSION_DEBUG] email={session.get('email')}")
        logger.info(f"[SESSION_DEBUG] auth_source={session.get('auth_source')}")
        cookie_header = request.headers.get('Cookie', 'NO COOKIE')
        logger.info(f"[SESSION_DEBUG] Cookie: {cookie_header[:100]}")
```

**Restart dashboard:**
```bash
sudo systemctl restart bravo-dashboard
```

**Check logs:**
```bash
tail -f /home/itcaohung/bravo/logs/dashboard.log | grep SESSION_DEBUG

# Expected after login:
# [SESSION_DEBUG] GET /dashboard
# [SESSION_DEBUG] logged_in=True
# [SESSION_DEBUG] email=xxx@oshima.vn
# [SESSION_DEBUG] Cookie header: session=xxxxx...

# Nếu logged_in=None → Session không được restore
```

#### Fix 4: Nginx Reverse Proxy Headers

**Kiểm tra Nginx config:**

File: `/etc/nginx/sites-available/agentsv2.oshima.vn`

```nginx
location / {
    proxy_pass http://127.0.0.1:8060;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;  # ← QUAN TRỌNG
    proxy_set_header X-Forwarded-Host $host;     # ← QUAN TRỌNG
}
```

**Nếu thiếu `X-Forwarded-Proto` và `X-Forwarded-Host`:**
```bash
# Thêm vào Nginx config
sudo nano /etc/nginx/sites-available/agentsv2.oshima.vn

# Reload Nginx
sudo nginx -t
sudo systemctl reload nginx
```

### 14.5. Quick Fix Command

Nếu bị redirect loop, thử các command sau:

```bash
# 1. Restart Redis để clear old sessions
sudo systemctl restart redis

# 2. Clear invalidated users cache
redis-cli
> DEL bravo:invalidated_users
> exit

# 3. Restart dashboard
sudo systemctl restart bravo-dashboard

# 4. Check logs
tail -f /home/itcaohung/bravo/logs/dashboard.log

# 5. Test login lại
# Mở browser → Clear cookies → Login lại
```

### 14.6. Root Cause Summary

Nguyên nhân chính của redirect loop thường là:

**Scenario A: Session Cookie Domain Mismatch**
- User login qua `https://ocrm.oshima.vn` (OAuth2)
- Callback redirect về `https://agentsv2.oshima.vn/oauth/callback`
- Session cookie được set cho domain `agentsv2.oshima.vn`
- **VẤN ĐỀ:** Nếu user access từ domain khác → Cookie không được gửi

**Scenario B: Nginx Reverse Proxy Issue**
- Nginx forward request đến Flask
- Flask set cookie với `Secure=True`, `SameSite=Lax`
- **VẤN ĐỀ:** Nếu Nginx không forward đúng headers (`X-Forwarded-Proto`) → Flask nghĩ request là HTTP → Cookie không được set

**Scenario C: WebView Cookie Blocking**
- iOS Safari WebView block cookies by default
- **GIẢI PHÁP:** Sử dụng WebView temp token (đã implement trong code)

---

## 15. Auto Permission Check Middleware (2025-12-15)

### 15.1. Vấn Đề Trước Đây

Trước đây, mỗi route cần được thêm decorator `@page_permission_required` thủ công:

```python
@app.route('/customer-debt')
@login_required
@page_permission_required('/customer-debt')  # ← Phải thêm thủ công
def customer_debt_page():
    ...
```

**Nhược điểm:**
- ❌ Dễ quên thêm decorator cho route mới
- ❌ Phải sửa từng route một khi có thay đổi
- ❌ Code bị duplicate
- ❌ Khó maintain khi có nhiều routes

### 15.2. Giải Pháp: Auto Permission Middleware

Thêm middleware tự động check permission cho **TẤT CẢ** page routes:

**File:** [`src/visualization/dashboard_app.py`](src/visualization/dashboard_app.py)

```python
@app.before_request
def auto_check_page_permission():
    """
    Middleware tự động check permission cho TẤT CẢ page routes
    Thay vì phải thêm @page_permission_required vào từng route thủ công
    
    Skip check cho:
    - Static files (/static, /dashboard/static)
    - API endpoints (/api)
    - Auth routes (/login, /logout, /oauth)
    - Health check (/health)
    """
    # Skip permission check for certain paths
    skip_paths = [
        '/static/', '/dashboard/static/',  # Static files
        '/api/',  # API endpoints (có check riêng)
        '/login', '/logout', '/logout-page',  # Auth routes
        '/oauth/', '/debug-',  # OAuth and debug routes
        '/health', '/favicon.ico',  # Health check and favicon
    ]
    
    # Check if should skip
    for skip in skip_paths:
        if request.path.startswith(skip) or request.path == skip.rstrip('/'):
            return None  # Continue processing
    
    # Only check for logged-in users accessing page routes
    if session.get('logged_in'):
        # Map URL path to page config path
        page_path = request.path
        if page_path.startswith('/dashboard/'):
            page_path = '/' + page_path[len('/dashboard/'):]
        
        # Check if this path has permission config
        page_config = get_page_config(page_path)
        
        # If page has permission config, check it
        if page_config and page_config.get('require_login'):
            has_permission, message, _ = check_page_permission(page_path)
            
            if not has_permission:
                logger.warning(f"[AUTO_PERMISSION] User {session.get('email')} denied access to {page_path}: {message}")
                return render_template('access_denied.html',
                    message=message,
                    page_name=page_config.get('name', page_path),
                    email=session.get('email')
                ), 403
            else:
                logger.info(f"[AUTO_PERMISSION] ✅ User {session.get('email')} granted access to {page_path}")
    
    return None  # Continue processing
```

### 15.3. Lợi Ích

- ✅ **Tự động**: Không cần thêm decorator thủ công cho mỗi route
- ✅ **Tập trung**: Logic check permission ở một nơi duy nhất
- ✅ **Dễ maintain**: Sửa một chỗ, áp dụng cho tất cả routes
- ✅ **An toàn**: Không thể quên check permission cho route mới
- ✅ **Linh hoạt**: Dựa vào `page_permissions.json` để configure

### 15.4. Flow Hoạt Động

```
User request → @app.before_request
      ↓
Check if path in skip_paths?
      ↓ NO
Check if user logged_in?
      ↓ YES
Get page_config from page_permissions.json
      ↓
Page has permission config?
      ↓ YES
Check permission với check_page_permission()
      ↓
Has permission?  ─── NO ──→ Return 403 + access_denied.html
      ↓ YES
Continue to route handler ✅
```

### 15.5. Configuration

Permission vẫn được config trong [`config/page_permissions.json`](config/page_permissions.json):

```json
{
  "pages": {
    "/": {
      "name": "Dashboard",
      "description": "Trang dashboard chính",
      "require_login": true,
      "allowed_roles": null,
      "enabled": true
    },
    "/customer-debt": {
      "name": "Customer Debt",
      "description": "Quản lý công nợ khách hàng",
      "ocrm_doctype": "Customer",
      "filter_field": "customer_code",
      "require_login": true,
      "enabled": true
    }
  }
}
```

**Chỉ cần thêm config vào JSON, middleware sẽ tự động check!**

### 15.6. Logs

Mỗi request sẽ được log:

```bash
# User có quyền
[AUTO_PERMISSION] ✅ User wsam5@oshima.vn granted access to /customer-debt

# User không có quyền
[AUTO_PERMISSION] User wsam5@oshima.vn denied access to /buttoanbutru: Admin only page
```

---

## 16. Fix Dashboard Permission Refresh (2025-12-15)

### 16.1. Vấn Đề

**Triệu chứng:**
- `/customer-debt-report`: Flash message hiện ngay, permission load lập tức ✅
- `/dashboard`: Phải F5 mới thấy permission được cập nhật ❌

### 16.2. Nguyên Nhân

Các route sử dụng decorators khác nhau:

```python
# Route /dashboard (CŨ)
@app.route('/')
@login_required  # ← Decorator cơ bản, không refresh permission
def dashboard():
    ...

# Route /customer-debt-report
@app.route('/customer-debt-report')
@login_required_with_sso_oauth2  # ← Decorator có refresh permission từ OCRM
def customer_debt_report_page():
    ...
```

**Sự khác biệt:**

| Decorator | Chức năng |
|-----------|-----------|
| `@login_required` | Chỉ check session có `logged_in=True` hay không |
| `@login_required_with_sso_oauth2` | Check session + **refresh user info từ OCRM** + refresh permissions |

### 16.3. Giải Pháp

Đổi decorator của route `/dashboard` từ `@login_required` sang `@login_required_with_sso_oauth2`:

**File:** [`src/visualization/dashboard_app.py`](src/visualization/dashboard_app.py)

```python
@app.route('/')
@login_required_with_sso_oauth2  # ← ĐÃ SỬA
def dashboard():
    """Trang dashboard chính"""
    # Build data_pages with permission filtering
    data_pages = build_data_pages_for_user()
    
    # Check admin status
    is_admin = session.get('is_admin', False) or session.get('auth_source') == 'local'
    
    return render_template(
        'dashboard.html',
        data_pages=data_pages,
        all_services=SERVICES,
        active_page='dashboard',
        is_admin=is_admin
    )
```

### 16.4. Kết Quả

Bây giờ khi user truy cập `/dashboard`:

1. ✅ Decorator `@login_required_with_sso_oauth2` tự động gọi OCRM API
2. ✅ Refresh user info (email, roles, permissions)
3. ✅ Flash message hiển thị (nếu có)
4. ✅ Permission được load **ngay lập tức** từ OCRM
5. ✅ **KHÔNG CẦN F5!**

### 16.5. So Sánh Before/After

**TRƯỚC ĐÂY:**
```
User vào /dashboard lần đầu
      ↓
@login_required check session
      ↓
Render page với permission CŨ (từ session)
      ↓
User phải F5 để trigger refresh ❌
```

**SAU KHI FIX:**
```
User vào /dashboard lần đầu
      ↓
@login_required_with_sso_oauth2
      ↓
Gọi OCRM API → Refresh user info + permissions
      ↓
Flash message hiện (nếu có thay đổi)
      ↓
Render page với permission MỚI ✅
```

### 16.6. Các Routes Nên Dùng `@login_required_with_sso_oauth2`

Các trang quan trọng cần refresh permission realtime:

- ✅ `/` (dashboard) - **ĐÃ FIX**
- ✅ `/customer-debt-report` - Đã dùng từ trước
- ✅ `/warehouse-inventory-report` - Nên cân nhắc
- ✅ Các trang có permission phức tạp

**Lưu ý:** `@login_required_with_sso_oauth2` gọi OCRM API mỗi lần load page, nên chỉ dùng cho các trang quan trọng. Các API endpoint vẫn dùng `@login_required` để tránh overhead.

---

## 17. Auto-Logout Khi OCRM Session Hết Hạn (Session Sync) - Cập Nhật 2025-12-15

### 17.1. Tóm Tắt

**Vấn đề:** Khi user logout khỏi OCRM, Dashboard không tự động logout → Gây nhầm lẫn và lỗi khi thao tác.

**Giải pháp:** Tích hợp session check vào [`csrf-helper.js`](src/visualization/static/js/csrf-helper.js) - file được load ở **19/30 templates** (63%).

**Kết quả:** 
- ✅ Kiểm tra session OCRM mỗi 5 giây
- ✅ Tự động logout khi OCRM session hết hạn
- ✅ Áp dụng cho TẤT CẢ pages có csrf-helper.js (không cần config thủ công)

### 17.2. Cách Hoạt Động

**File:** [`src/visualization/static/js/csrf-helper.js`](src/visualization/static/js/csrf-helper.js)

```javascript
// Session check được tích hợp vào csrf-helper.js
function checkSession() {
    originalFetch('/api/session/check')
        .then(response => {
            if (response.status === 401) {
                console.log('[SESSION_SYNC] Session expired, logging out...');
                window.location.href = '/logout';
            }
            return response.json();
        })
        .then(data => {
            if (data && !data.valid) {
                console.log('[SESSION_SYNC] Session invalid:', data.reason);
                window.location.href = '/logout';
            }
        })
        .catch(error => {
            console.warn('[SESSION_SYNC] Check failed:', error);
        });
}

// Check every 5 seconds
setInterval(checkSession, 5000);
```

### 17.3. Backend API Endpoint

**File:** [`src/visualization/dashboard_app.py`](src/visualization/dashboard_app.py#L766-L835)

```python
@app.route('/api/session/check')
def check_session():
    """
    Check if current dashboard session is still valid
    Returns session info + OCRM session status
    """
    if not session.get('logged_in'):
        return jsonify({'valid': False, 'reason': 'not_logged_in'}), 401
    
    auth_source = session.get('auth_source', '')
    
    # For local auth, always valid
    if auth_source == 'local':
        return jsonify({'valid': True, 'auth_source': 'local'})
    
    # For OCRM auth, check if OCRM session is still valid
    if auth_source in ['oauth2', 'ocrm', 'ocrm_oauth2']:
        # Call OCRM API: /api/method/frappe.auth.get_logged_user
        response = requests.get(
            'https://ocrm.oshima.vn/api/method/frappe.auth.get_logged_user',
            cookies=ocrm_cookies,
            allow_redirects=False
        )
        
        # If redirected or unauthorized, session expired
        if response.status_code in [301, 302, 401, 403]:
            return jsonify({'valid': False, 'reason': 'ocrm_session_expired'}), 401
        
        # If user is 'Guest', OCRM session expired
        logged_user = response.json().get('message')
        if not logged_user or logged_user == 'Guest':
            return jsonify({'valid': False, 'reason': 'ocrm_session_expired'}), 401
        
        return jsonify({'valid': True, 'ocrm_user': logged_user})
```

### 17.4. Flow Hoạt Động

```
┌─────────────────────────────────────────────────────────────┐
│ User đang ở Dashboard page (customer-debt, tools, etc.)    │
│ csrf-helper.js được load tự động                            │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│ setInterval: Check session mỗi 5 giây                       │
│ fetch('/api/session/check')                                 │
└─────────────────────────────────────────────────────────────┘
                        │
        ┌───────────────┴───────────────┐
        ▼                               ▼
┌──────────────────┐          ┌─────────────────────┐
│ Response 200 OK  │          │ Response 401        │
│ Session còn hợp lệ│         │ OCRM đã logout      │
│ → Tiếp tục check │          │ → window.location = │
└──────────────────┘          │   '/logout'         │
                              └─────────────────────┘
```

### 17.5. Các Templates Được Áp Dụng Tự Động

Tất cả **19 templates** sau đây đã có session check tự động (vì đều load `csrf-helper.js`):

| Template | Route | Auto-Logout |
|----------|-------|-------------|
| dashboard.html | `/` | ✅ |
| customer_debt.html | `/customer-debt` | ✅ |
| customer_debt_report.html | `/customer-debt-report` | ✅ |
| buttoanbutru.html | `/buttoanbutru` | ✅ |
| tools.html | `/tools` | ✅ |
| scheduler_manager.html | `/scheduler-manager` | ✅ |
| security_monitor.html | `/security-monitor` | ✅ |
| warehouse_inventory_report.html | `/warehouse-inventory-report` | ✅ |
| debt_check_report.html | `/debt-check-report` | ✅ |
| service_detail.html | `/services/<name>` | ✅ |
| sp_data_viewer.html | `/sp-data/<name>` | ✅ |
| vB20Customer_table.html | `/vb20-customer` | ✅ |
| scheduler_report.html | `/scheduler-report` | ✅ |
| usp_*.html (7 templates) | Various USP pages | ✅ |

### 17.6. Templates Không Cần Session Check

Các template sau **KHÔNG cần** session check (do đặc thù trang):

- `login.html` - Trang login
- `logout_ocrm.html` - Đang logout
- `error.html` - Trang lỗi
- `access_denied.html` - Trang từ chối truy cập

### 17.7. Debugging

**Mở Browser Console để xem logs:**

```javascript
// Session check thành công
[SESSION_SYNC] Auto-logout monitoring started - checks every 5 seconds

// Session hết hạn → Auto-logout
[SESSION_SYNC] Session expired, logging out...
// → Redirect to /logout

// Lỗi network (ignore để tránh false logout)
[SESSION_SYNC] Check failed: TypeError: Failed to fetch
```

### 17.8. Tại Sao Tích Hợp Vào csrf-helper.js?

**Ưu điểm:**
- ✅ **Tự động áp dụng**: Không cần thêm thủ công vào từng template
- ✅ **Dễ maintain**: Chỉ cần sửa 1 file thay vì 20+ templates
- ✅ **Coverage cao**: 19/30 templates (63%) tự động có session check
- ✅ **Không trùng lặp**: csrf-helper.js đã được load sẵn, không tốn thêm request

**So với cách cũ (thêm script riêng vào từng page):**
- ❌ Phải thêm `<script src="session-sync.js">` vào 20+ templates
- ❌ Dễ quên khi tạo template mới
- ❌ Khó maintain khi cần thay đổi logic

### 17.9. Lưu Ý Khi Tạo Template Mới

Khi tạo template mới, **luôn thêm csrf-helper.js** để có cả CSRF protection và auto-logout:

```html
<!-- Template mới -->
<script src="{{ url_for('static', filename='js/csrf-helper.js') }}"></script>

<!-- ✅ Tự động có:
  - CSRF protection cho POST/PUT/DELETE
  - Session check mỗi 5 giây
  - Auto-logout khi OCRM session hết hạn
-->
```

---

## 18. Liên Hệ

- **OCRM Admin**: Quản lý roles và permissions trong OCRM
- **Dashboard Admin**: Cấu hình `page_permissions.json`
- **Redis Admin**: Xem logs, kiểm tra session tại `redis-cli`
- **Nginx Admin**: Kiểm tra reverse proxy headers và SSL configuration
