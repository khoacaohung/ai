"""
Test lưu thông tin với fact_map sạch để verify logic
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from core_logic.helpers import call_llm_to_classify, load_user_fact_dict, save_user_fact_dict
from langchain_openai import ChatOpenAI

async def test_save_sequence():
    """Test sequence lưu thông tin để verify fact_key classification"""
    
    user_id = "onsm@oshima.vn"
    
    # Setup LLM
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0
    )
    
    # Test sequence
    test_cases = [
        ("lưu thông tin tôi thích ăn cá", "Expected: so_thich_an_uong hoặc thuc_pham"),
        ("lưu thông tin pass server là 123456", "Expected: server_thong_tin hoặc mat_khau"),
        ("lưu thông tin tôi thích ăn cá hồi", "Expected: TÁI SỬ DỤNG fact_key từ lần 1"),
        ("lưu thông tin địa chỉ nhà tôi ở Hà Nội", "Expected: dia_chi hoặc thong_tin_ca_nhan"),
    ]
    
    print("="*80)
    print("TEST SEQUENCE: Verify Fact Classification Logic")
    print("="*80)
    
    for idx, (query, expected) in enumerate(test_cases, 1):
        print(f"\n{'='*80}")
        print(f"TEST {idx}: {query}")
        print(f"Expected: {expected}")
        print("-"*80)
        
        # Load current fact_map
        fact_map = load_user_fact_dict(user_id)
        print(f"📋 Current fact_map entries: {len(fact_map)}")
        if fact_map:
            print("   Existing keys:")
            seen = set()
            for data in fact_map.values():
                if isinstance(data, dict):
                    key = data.get("key")
                    label = data.get("label")
                    if key and key not in seen:
                        print(f"      - {key} ({label})")
                        seen.add(key)
        
        # Classify
        fact_key, fact_label, core_term = await call_llm_to_classify(
            llm, query, fact_map
        )
        
        print(f"\n✅ RESULT:")
        print(f"   fact_key: '{fact_key}'")
        print(f"   fact_label: '{fact_label}'")
        print(f"   core_term: '{core_term}'")
        
        # Update fact_map (simulate save)
        if core_term and core_term.strip().lower() != "all":
            cache_key = core_term.strip().lower()
            fact_map[cache_key] = {"key": fact_key, "label": fact_label}
            save_user_fact_dict(user_id, fact_map)
            print(f"\n💾 Updated fact_map: '{cache_key}' -> '{fact_key}'")
    
    print("\n" + "="*80)
    print("✅ TEST COMPLETE!")
    print("="*80)
    
    # Show final fact_map
    final_map = load_user_fact_dict(user_id)
    print(f"\n📊 FINAL FACT_MAP ({len(final_map)} entries):")
    for key, value in final_map.items():
        print(f"   '{key}': {value}")

if __name__ == "__main__":
    asyncio.run(test_save_sequence())
