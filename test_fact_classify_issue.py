"""
Test để kiểm tra vấn đề fact_key không được GPT tạo đúng
"""
import asyncio
import sys
import os

# Add project root
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from core_logic.helpers import call_llm_to_classify, load_user_fact_dict
from langchain_openai import ChatOpenAI

async def test_classify():
    """Test với fact_map thực tế"""
    
    # Load fact_map của user
    user_id = "onsm@oshima.vn"
    fact_map = load_user_fact_dict(user_id)
    
    print("="*60)
    print("FACT MAP HIỆN TẠI:")
    print("="*60)
    for key, value in list(fact_map.items())[:5]:
        print(f"  '{key}': {value}")
    print(f"  ... (total: {len(fact_map)} entries)")
    
    # Setup LLM
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0
    )
    
    # Test cases
    test_cases = [
        "tôi thích ăn cá",
        "lưu thông tin tôi thích ăn cá",
        "ăn cá hồi ngon lắm",
        "pass server của tôi",
        "địa chỉ nhà tôi ở Hà Nội"
    ]
    
    print("\n" + "="*60)
    print("TEST CLASSIFY:")
    print("="*60)
    
    for query in test_cases:
        print(f"\n📝 Query: '{query}'")
        fact_key, fact_label, core_term = await call_llm_to_classify(
            llm, query, fact_map
        )
        print(f"   → fact_key: '{fact_key}'")
        print(f"   → fact_label: '{fact_label}'")
        print(f"   → core_term: '{core_term}'")
        
        # Check if should reuse
        if "ăn" in query or "cá" in query:
            if fact_key == "thuc_pham":
                print("   ✅ ĐÚNG: Đã tái sử dụng fact_key 'thuc_pham'")
            else:
                print(f"   ❌ SAI: Tạo mới '{fact_key}' thay vì dùng 'thuc_pham'")

if __name__ == "__main__":
    asyncio.run(test_classify())
