"""
Test fact_dict flow: Lần 1 tạo mới, lần 2 tái sử dụng
"""
import asyncio
import os
import json
from core_logic.helpers import (
    call_llm_to_classify, 
    load_user_fact_dict, 
    save_user_fact_dict,
    get_user_fact_dict_path,
    _CLASSIFY_CACHE
)
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

load_dotenv()

async def main():
    user_id = "test_user_123"
    
    # Clear cache
    _CLASSIFY_CACHE.clear()
    
    # Delete existing fact_dict if any
    fact_path = get_user_fact_dict_path(user_id)
    if os.path.exists(fact_path):
        os.remove(fact_path)
        print(f"✅ Deleted old fact_dict: {fact_path}\n")
    
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    
    print("="*60)
    print("TEST 1: Lưu note đầu tiên - phải TẠO MỚI fact_key")
    print("="*60)
    
    # Load fact_dict (should be empty)
    fact_dict = load_user_fact_dict(user_id)
    print(f"fact_dict hiện tại: {fact_dict}\n")
    
    # Classify note 1
    note1 = "tôi thích ăn phở bò"
    fact_key_1, fact_label_1, core_term_1 = await call_llm_to_classify(
        llm, note1, fact_dict
    )
    print(f"\nNote 1: '{note1}'")
    print(f"  → fact_key: {fact_key_1}")
    print(f"  → fact_label: {fact_label_1}")
    print(f"  → core_query_term: {core_term_1}")
    
    # Save to fact_dict
    if core_term_1 and core_term_1.strip().lower() != "all":
        cache_key = core_term_1.strip().lower()
        fact_dict[cache_key] = {"key": fact_key_1, "label": fact_label_1}
        save_user_fact_dict(user_id, fact_dict)
        print(f"\n✅ Saved to fact_dict: '{cache_key}' -> '{fact_key_1}'")
    
    print("\n" + "="*60)
    print("TEST 2: Lưu note thứ 2 - phải TÁI SỬ DỤNG fact_key")
    print("="*60)
    
    # Load fact_dict again (should have note 1's key)
    fact_dict = load_user_fact_dict(user_id)
    print(f"\nfact_dict hiện tại: {json.dumps(fact_dict, ensure_ascii=False, indent=2)}\n")
    
    # Classify note 2 (similar topic)
    note2 = "tôi chỉ thích ăn bánh mì"
    fact_key_2, fact_label_2, core_term_2 = await call_llm_to_classify(
        llm, note2, fact_dict
    )
    print(f"\nNote 2: '{note2}'")
    print(f"  → fact_key: {fact_key_2}")
    print(f"  → fact_label: {fact_label_2}")
    print(f"  → core_query_term: {core_term_2}")
    
    # Check if reused
    if fact_key_2 == fact_key_1:
        print(f"\n✅ SUCCESS: Đã TÁI SỬ DỤNG fact_key '{fact_key_1}'")
    else:
        print(f"\n❌ FAILED: Tạo mới fact_key '{fact_key_2}' thay vì dùng '{fact_key_1}'")
    
    print("\n" + "="*60)
    print("TEST 3: Lưu note khác topic - phải TẠO MỚI fact_key khác")
    print("="*60)
    
    # Classify note 3 (different topic)
    note3 = "địa chỉ email của tôi là test@example.com"
    fact_key_3, fact_label_3, core_term_3 = await call_llm_to_classify(
        llm, note3, fact_dict
    )
    print(f"\nNote 3: '{note3}'")
    print(f"  → fact_key: {fact_key_3}")
    print(f"  → fact_label: {fact_label_3}")
    print(f"  → core_query_term: {core_term_3}")
    
    # Check if different
    if fact_key_3 != fact_key_1:
        print(f"\n✅ SUCCESS: Đã TẠO MỚI fact_key '{fact_key_3}' (khác '{fact_key_1}')")
    else:
        print(f"\n❌ FAILED: Vẫn dùng fact_key '{fact_key_1}' cho topic khác")
    
    # Cleanup
    if os.path.exists(fact_path):
        os.remove(fact_path)
        print(f"\n🧹 Cleaned up test fact_dict")

if __name__ == "__main__":
    asyncio.run(main())
