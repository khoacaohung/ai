"""
Product Tools for SELL Mode
----------------------------
Tools for product search and management in OCRM system.

Tools:
- tim_san_pham: Tìm kiếm sản phẩm trong hệ thống OCRM
"""

from typing import List, Dict, Any
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# Import OCRM API
import ocrm_api


# ============================================================
# TOOL: TÌM SẢN PHẨM (SELL MODE)
# ============================================================

async def tim_san_pham(
    search_text: str,
    user_email: str,
    limit: int = 20,
    warehouse: str = "Kho Hà Nội - O"
) -> dict:
    """
    Tìm kiếm sản phẩm trong hệ thống OCRM.
    
    Use case:
    - User hỏi về sản phẩm: "tìm máy cắt cỏ", "có máy khoan nào không?"
    - SELL mode only
    
    Args:
        search_text: Từ khóa tìm kiếm (tên hoặc mã sản phẩm)
        user_email: Email của user (dùng để call API)
        limit: Số lượng sản phẩm tối đa trả về (default: 20)
        warehouse: Kho hàng (default: "Kho Hà Nội - O")
    
    Returns:
        dict: {
            "success": bool,
            "products": List[dict],  # Danh sách sản phẩm
            "count": int,            # Số lượng sản phẩm tìm thấy
            "message": str           # Thông báo kết quả
        }
    """
    print(f"🔍 [ProductTool] Tìm sản phẩm: '{search_text}' cho user: {user_email}")
    
    try:
        # Call OCRM API to search products
        # Get all pages to ensure we have all matching products
        all_products = await ocrm_api.search_products(
            search_text=search_text,
            user_id=user_email,
            page_num=1,
            warehouse=warehouse,
            max_pages=20,
            get_all_pages=True
        )
        
        if not all_products:
            return {
                "success": False,
                "products": [],
                "count": 0,
                "message": f"❌ Không tìm thấy sản phẩm nào khớp với: '{search_text}'"
            }
        
        # Limit results
        limited_products = all_products[:limit]
        
        # Format product list for display
        product_list = []
        for product in limited_products:
            item_name = product.get('item_name', product.get('name', 'N/A'))
            item_code = product.get('itemcode', product.get('item_code', product.get('code', 'N/A')))
            price = product.get('price', 0)
            stock = product.get('actual_qty', product.get('stock', 0))
            
            product_info = {
                "name": item_name,
                "code": item_code,
                "price": price,
                "stock": stock,
                "formatted": f"• **{item_name}** (Mã: `{item_code}`) - Giá: {price:,.0f} VND - Tồn kho: {stock}"
            }
            product_list.append(product_info)
        
        # Build result message
        total_found = len(all_products)
        showing = len(limited_products)
        
        message_lines = [f"✅ Tìm thấy {total_found} sản phẩm khớp với '{search_text}'"]
        if showing < total_found:
            message_lines.append(f"(Hiển thị {showing} sản phẩm đầu tiên)")
        message_lines.append("")
        
        # Add product list
        for product in product_list:
            message_lines.append(product["formatted"])
        
        result_message = "\n".join(message_lines)
        
        print(f"✅ [ProductTool] Tìm thấy {total_found} sản phẩm, hiển thị {showing}")
        
        return {
            "success": True,
            "products": product_list,
            "count": total_found,
            "message": result_message
        }
        
    except Exception as e:
        error_msg = f"❌ Lỗi khi tìm kiếm sản phẩm: {str(e)}"
        print(f"❌ [ProductTool] {error_msg}")
        return {
            "success": False,
            "products": [],
            "count": 0,
            "message": error_msg
        }


# ============================================================
# TOOL EXECUTION WRAPPERS
# ============================================================

async def execute_tim_san_pham(context, search_text: str, limit: int = 20) -> dict:
    """
    Wrapper cho tim_san_pham tool - tìm kiếm sản phẩm.
    
    Args:
        context: UserContext object
        search_text: Từ khóa tìm kiếm
        limit: Số lượng sản phẩm tối đa (default: 20)
    
    Returns:
        dict: Kết quả tìm kiếm với format chuẩn
            {
                "type": "text",
                "content": "...",
                "success": bool,
                "products": [...],
                "count": int
            }
    """
    result = await tim_san_pham(
        search_text=search_text,
        user_email=context.user_email,
        limit=limit,
        warehouse="Kho Hà Nội - O"
    )
    
    # Convert to standard format (type + content instead of message)
    return {
        "type": "text",
        "content": result.get("message", ""),
        "success": result.get("success", False),
        "products": result.get("products", []),
        "count": result.get("count", 0)
    }


# ============================================================
# EXPORTS
# ============================================================

__all__ = [
    "tim_san_pham",
    "execute_tim_san_pham",
]
