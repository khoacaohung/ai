"""
OCRM API Manager
----------------
Module xử lý tất cả các API calls đến hệ thống OCRM (Oshima CRM).

Chức năng:
- Gọi API tìm kiếm sản phẩm (searchlistproductnew)
- Gọi API chi tiết sản phẩm (getproductdetail)
- Gọi API báo cáo/dashboard (salesperson)
- Gọi API user info (getuserocrm)
- Gọi API push notification (createpushnoti)
- Gọi API đổi mật khẩu (changepassword)

Tất cả các hàm đều:
- Xử lý timeout và retry
- Parse JSON response
- Handle errors gracefully
"""

import os
import json
import asyncio
from typing import Union, List, Dict, Optional, Any
from datetime import datetime, timedelta
import pytz
import requests
from html import unescape
import re

# ============================================================
# CONSTANTS & CONFIG
# ============================================================

# Timezone
VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")

# API URLs
PUSH_API_URL = "https://ocrm.oshima.vn/api/method/createpushnoti"
PUSH_DEFAULT_URL = "https://ocrm.oshima.vn/app/server-script/tao%20pushnoti"
SEARCH_API_URL = "https://ocrm.oshima.vn/api/method/searchlistproductnew"
DETAIL_API_URL = "https://ocrm.oshima.vn/api/method/getproductdetail"
CHART_API_URL = "https://ocrm.oshima.vn/api/method/salesperson"
GETUSER_API_URL = os.getenv("GETUSER_API_URL", "https://ocrm.oshima.vn/api/method/getuserocrm")
CHANGEPASS_API_URL = "https://ocrm.oshima.vn/api/method/changepassword"

# API Token
PUSH_API_TOKEN = os.getenv("OCRMPUSH_TOKEN", "1773d804508a47b:d3ca2affa83ccab")

# Request settings
PUSH_TIMEOUT = float(os.getenv("PUSH_TIMEOUT", "40"))
PUSH_VERIFY_TLS = (os.getenv("PUSH_VERIFY_TLS", "1") == "1")

# Session (reuse connection)
PUSH_SESSION = requests.Session()

# ============================================================
# HELPER FUNCTIONS
# ============================================================

def _get_current_month_dates() -> tuple[str, str]:
    """Lấy ngày đầu và cuối tháng hiện tại (format: YYYY-MM-DD)"""
    now = datetime.now(VN_TZ)
    from_date = now.replace(day=1).strftime("%Y-%m-%d")
    
    # Tính ngày cuối tháng
    if now.month == 12:
        to_date = now.replace(year=now.year + 1, month=1, day=1) - timedelta(days=1)
    else:
        to_date = now.replace(month=now.month + 1, day=1) - timedelta(days=1)
    
    return from_date, to_date.strftime("%Y-%m-%d")


def _html_to_markdown_parser(html_str: Optional[str]) -> str:
    """
    Chuyển HTML sang Markdown đơn giản.
    Xử lý: <ul>, <li>, <p>, <strong>, <b>, <i>, <em>, <br>
    """
    if not html_str or not isinstance(html_str, str):
        return ""
    
    text = html_str
    
    # Unescape HTML entities
    text = unescape(text)
    
    # Convert tags
    text = re.sub(r'<strong>(.*?)</strong>', r'**\1**', text, flags=re.IGNORECASE)
    text = re.sub(r'<b>(.*?)</b>', r'**\1**', text, flags=re.IGNORECASE)
    text = re.sub(r'<i>(.*?)</i>', r'*\1*', text, flags=re.IGNORECASE)
    text = re.sub(r'<em>(.*?)</em>', r'*\1*', text, flags=re.IGNORECASE)
    
    # Lists
    text = re.sub(r'<li>(.*?)</li>', r'• \1\n', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<ul[^>]*>(.*?)</ul>', r'\1', text, flags=re.IGNORECASE | re.DOTALL)
    
    # Paragraphs & breaks
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'<p[^>]*>(.*?)</p>', r'\1\n\n', text, flags=re.IGNORECASE | re.DOTALL)
    
    # Remove remaining tags
    text = re.sub(r'<[^>]+>', '', text)
    
    # Clean whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = text.strip()
    
    return text


def _get_detail_field(detail_data: dict, field_name: str) -> Optional[str]:
    """
    Trích xuất field từ response API detail.
    Xử lý cấu trúc { "message": {...} } hoặc { "data": {...} }
    """
    try:
        if isinstance(detail_data, dict):
            # Try message first
            if "message" in detail_data and isinstance(detail_data["message"], dict):
                return detail_data["message"].get(field_name)
            # Then try data
            elif "data" in detail_data and isinstance(detail_data["data"], dict):
                return detail_data["data"].get(field_name)
            # Direct field
            else:
                return detail_data.get(field_name)
        return None
    except Exception:
        return None


# ============================================================
# CORE API FUNCTIONS (SYNC - để dùng với asyncio.to_thread)
# ============================================================

def _call_api_sync(url: str, api_params: dict) -> dict:
    """
    (SYNC) Gọi API OCRM với params.
    Returns: dict (parsed JSON) hoặc error dict
    """
    try:
        resp = PUSH_SESSION.get(
            url,
            headers={"Authorization": f"token {PUSH_API_TOKEN}"},
            params=api_params,
            timeout=(3.05, PUSH_TIMEOUT),
            verify=PUSH_VERIFY_TLS,
        )
        if 200 <= resp.status_code < 300:
            return resp.json()
        else:
            return {
                "error": f"API Error {resp.status_code}",
                "details": resp.text[:300]
            }
    except Exception as e:
        return {
            "error": "Lỗi kết nối Python",
            "details": str(e)
        }


def _call_api_post_sync(url: str, payload: dict) -> dict:
    """
    (SYNC) Gọi API OCRM với POST method.
    Returns: dict (parsed JSON) hoặc error dict
    """
    try:
        resp = PUSH_SESSION.post(
            url,
            headers={"Authorization": f"token {PUSH_API_TOKEN}"},
            json=payload,
            timeout=(3.05, PUSH_TIMEOUT),
            verify=PUSH_VERIFY_TLS,
        )
        if 200 <= resp.status_code < 300:
            return resp.json()
        else:
            return {
                "error": f"API Error {resp.status_code}",
                "details": resp.text[:300]
            }
    except Exception as e:
        return {
            "error": "Lỗi kết nối Python",
            "details": str(e)
        }


def _parse_product_list(api_data: Union[dict, list]) -> list:
    """
    Parse cấu trúc JSON của API tìm kiếm sản phẩm.
    Xử lý nhiều format khác nhau:
    - { data: { listproduct: [...] } }
    - { message: [...] }
    - { data: [...] }
    - [...]
    """
    try:
        if isinstance(api_data, dict) and "data" in api_data and \
           isinstance(api_data["data"], dict) and "listproduct" in api_data["data"]:
            return api_data["data"]["listproduct"]
        elif isinstance(api_data, dict) and "message" in api_data:
            return api_data["message"]
        elif isinstance(api_data, dict) and "data" in api_data and isinstance(api_data["data"], list):
            return api_data["data"]
        elif isinstance(api_data, list):
            return api_data
        return []
    except Exception:
        return []


# ============================================================
# PUBLIC API FUNCTIONS (ASYNC)
# ============================================================

async def search_products(
    search_text: str,
    user_id: str,
    page_num: int = 1,
    warehouse: str = "Kho Hà Nội - O",
    max_pages: int = 20,
    get_all_pages: bool = False
) -> List[dict]:
    """
    Tìm kiếm sản phẩm trên OCRM.
    
    Args:
        search_text: Từ khóa tìm kiếm
        user_id: ID user (email)
        page_num: Số trang bắt đầu (default: 1)
        warehouse: Kho hàng (default: "Kho Hà Nội - O")
        max_pages: Số trang tối đa nếu get_all_pages=True
        get_all_pages: Lấy tất cả trang hay chỉ 1 trang
    
    Returns:
        List[dict]: Danh sách sản phẩm
    """
    all_products = []
    current_page = page_num
    
    base_params = {
        "searchText": search_text,
        "user": user_id,
        "filterdata": "{}",
        "customer": "",
        "guest": "",
        "cartname": "",
        "minprice": 0,
        "maxprice": 9999999999,
        "sortBy": "",
        "listCheckedCategory": "",
        "listCheckedBrands": "",
        "listCheckItemGroupCrm": "",
        "listCheckDocQuyen": "",
        "warehouse": warehouse,
        "typeOrder": ""
    }
    
    if not get_all_pages:
        # Chỉ lấy 1 trang
        base_params['pageNum'] = str(page_num)
        api_data = await asyncio.to_thread(_call_api_sync, SEARCH_API_URL, base_params)
        
        if isinstance(api_data, dict) and "error" in api_data:
            return []
        
        return _parse_product_list(api_data)
    
    # Lấy tất cả trang
    while current_page <= max_pages:
        current_params = base_params.copy()
        current_params['pageNum'] = str(current_page)
        
        api_data = await asyncio.to_thread(_call_api_sync, SEARCH_API_URL, current_params)
        
        if isinstance(api_data, dict) and "error" in api_data:
            break
        
        page_products = _parse_product_list(api_data)
        
        if not page_products:
            break
        
        all_products.extend(page_products)
        current_page += 1
    
    return all_products


async def get_product_detail(item_code: str, user_id: str) -> dict:
    """
    Lấy chi tiết sản phẩm từ OCRM.
    
    Args:
        item_code: Mã sản phẩm
        user_id: ID user (email)
    
    Returns:
        dict: Chi tiết sản phẩm hoặc error dict
    """
    detail_params = {
        "prodcutname": item_code,
        "user": user_id
    }
    
    return await asyncio.to_thread(_call_api_sync, DETAIL_API_URL, detail_params)


async def get_multiple_product_details(
    products: List[dict],
    user_id: str
) -> List[dict]:
    """
    Lấy chi tiết nhiều sản phẩm CÙNG LÚC (parallel).
    
    Args:
        products: List sản phẩm (phải có 'itemcode')
        user_id: ID user (email)
    
    Returns:
        List[dict]: Danh sách chi tiết sản phẩm (có thể chứa error)
    """
    tasks = []
    valid_products = []
    
    for product in products:
        item_code = product.get('itemcode')
        if item_code:
            detail_params = {
                "prodcutname": item_code,
                "user": user_id
            }
            tasks.append(asyncio.to_thread(_call_api_sync, DETAIL_API_URL, detail_params))
            valid_products.append(product)
    
    if not tasks:
        return []
    
    results = await asyncio.gather(*tasks)
    return results


async def get_chart_dashboard(from_date: Optional[str] = None, to_date: Optional[str] = None) -> dict:
    """
    Lấy dữ liệu báo cáo/dashboard từ OCRM.
    
    Args:
        from_date: Ngày bắt đầu (YYYY-MM-DD). Nếu None, lấy đầu tháng hiện tại
        to_date: Ngày kết thúc (YYYY-MM-DD). Nếu None, lấy cuối tháng hiện tại
    
    Returns:
        dict: Dữ liệu dashboard hoặc error dict
    """
    if not from_date or not to_date:
        from_date, to_date = _get_current_month_dates()
    
    params = {
        "from_date": from_date,
        "to_date": to_date
    }
    
    return await asyncio.to_thread(_call_api_sync, CHART_API_URL, params)


async def get_user_info(email: str) -> dict:
    """
    Lấy thông tin user từ OCRM.
    
    Args:
        email: Email user cần tra cứu
    
    Returns:
        dict: Thông tin user hoặc error dict
    """
    params = {"email": email}
    return await asyncio.to_thread(_call_api_sync, GETUSER_API_URL, params)


async def send_push_notification(
    user_email: str,
    title: str,
    body: str,
    url: Optional[str] = None
) -> dict:
    """
    Gửi push notification qua OCRM.
    
    Args:
        user_email: Email user nhận notification
        title: Tiêu đề notification
        body: Nội dung notification
        url: URL redirect (optional)
    
    Returns:
        dict: Response từ API hoặc error dict
    """
    payload = {
        "user": user_email,
        "title": title,
        "body": body,
        "url": url or PUSH_DEFAULT_URL
    }
    
    return await asyncio.to_thread(_call_api_post_sync, PUSH_API_URL, payload)


async def change_password(email: str, new_password: str) -> dict:
    """
    Đổi mật khẩu user trên OCRM.
    
    Args:
        email: Email user
        new_password: Mật khẩu mới (plain text)
    
    Returns:
        dict: Response từ API hoặc error dict
    """
    payload = {
        "email": email,
        "new_password": new_password
    }
    
    return await asyncio.to_thread(_call_api_post_sync, CHANGEPASS_API_URL, payload)


# ============================================================
# FORMATTING FUNCTIONS
# ============================================================

def format_product_list_markdown(products: List[dict]) -> str:
    """
    Format danh sách sản phẩm thành Markdown.
    
    Args:
        products: List sản phẩm từ search_products()
    
    Returns:
        str: Markdown formatted string
    """
    if not products:
        return "ℹ️ Không tìm thấy sản phẩm nào."
    
    lines = [f"✅ Tìm thấy {len(products)} sản phẩm:\n"]
    
    for i, product in enumerate(products, 1):
        name = product.get('item_name', product.get('name', 'N/A'))
        code = product.get('itemcode', product.get('item_code', product.get('code', 'N/A')))
        price = product.get('price', 0)
        
        lines.append(f"{i}. **{name}** (Mã: `{code}`) - Giá: {price:,.0f} VND")
    
    return "\n".join(lines)


def format_product_detail_clean(
    search_product: dict,
    detail_data: dict
) -> dict:
    """
    Ghép dữ liệu từ search + detail thành 1 dict sạch.
    
    Args:
        search_product: Dict sản phẩm từ search_products()
        detail_data: Dict chi tiết từ get_product_detail()
    
    Returns:
        dict: Dữ liệu sản phẩm đã clean
    """
    # Xử lý image URL
    relative_path = search_product.get('avatarproduct')
    full_image_url = None
    
    if relative_path:
        if not relative_path.startswith('http'):
            # Xử lý double slash
            if relative_path.startswith('//'):
                relative_path = relative_path[1:]
            elif not relative_path.startswith('/'):
                relative_path = '/' + relative_path
            
            full_image_url = f"https://ocrm.oshima.vn{relative_path}"
        else:
            full_image_url = relative_path
    
    return {
        # Từ search
        "item_name": search_product.get('item_name', 'N/A'),
        "item_code": search_product.get('itemcode', 'N/A'),
        "image": full_image_url,
        "url": search_product.get('url'),
        "category": search_product.get('category'),
        "price": search_product.get('price', 0),
        
        # Từ detail
        "description": _get_detail_field(detail_data, "description22"),
        "advantages": _get_detail_field(detail_data, "product_advantages"),
        "specifications": _get_detail_field(detail_data, "product_specifications"),
        "video": _get_detail_field(detail_data, "testvideo")
    }


def format_product_detail_markdown(clean_data: dict) -> str:
    """
    Format chi tiết sản phẩm thành Markdown.
    
    Args:
        clean_data: Dict từ format_product_detail_clean()
    
    Returns:
        str: Markdown formatted string
    """
    lines = []
    
    # Header
    lines.append(f"### {clean_data['item_name']} (Mã: `{clean_data['item_code']}`)")
    lines.append("---")
    lines.append("")
    
    # Price
    if clean_data.get('price'):
        lines.append(f"**Giá:** {clean_data['price']:,.0f} VND")
        lines.append("")
    
    # Description
    description_md = _html_to_markdown_parser(clean_data.get("description"))
    if description_md:
        lines.append("**Mô tả:**")
        lines.append(description_md)
        lines.append("")
    
    # Advantages
    advantages_md = _html_to_markdown_parser(clean_data.get("advantages"))
    if advantages_md:
        lines.append("**Ưu điểm nổi bật:**")
        lines.append(advantages_md)
        lines.append("")
    
    # Specifications
    specifications_md = _html_to_markdown_parser(clean_data.get("specifications"))
    if specifications_md:
        lines.append("**Thông số kỹ thuật:**")
        lines.append(specifications_md)
        lines.append("")
    
    # Video
    video_url = clean_data.get("video")
    if video_url and video_url.strip().startswith("http"):
        lines.append("**Video:**")
        lines.append(video_url.strip())
        lines.append("")
    
    # Image
    if clean_data.get("image"):
        lines.append(f"![{clean_data['item_name']}]({clean_data['image']})")
    
    return "\n".join(lines)


def format_chart_data_summary(chart_data: dict, query: str = "") -> str:
    """
    Format dữ liệu chart/dashboard để hiển thị.
    (Hàm này trả về raw JSON, có thể dùng LLM để phân tích)
    
    Args:
        chart_data: Dict từ get_chart_dashboard()
        query: Câu hỏi của user (optional)
    
    Returns:
        str: JSON string hoặc error message
    """
    if isinstance(chart_data, dict) and "error" in chart_data:
        return f"❌ Lỗi khi lấy dữ liệu dashboard: {chart_data.get('details')}"
    
    return json.dumps(chart_data, indent=2, ensure_ascii=False)
