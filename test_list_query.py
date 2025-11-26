"""
Test GPT classify với câu hỏi có "danh sách", "ds"
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from core_logic.helpers import call_llm_to_classify, load_user_fact_dict
from langchain_openai import ChatOpenAI

async def test_list_questions():
    """Test câu hỏi có 'danh sách', 'ds' - phải trả về core_query_term = ALL"""
    
    user_id = "onsm@oshima.vn"
    fact_map = load_user_fact_dict(user_id)
    
    # Setup LLM
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0
    )
    
    # Test cases
    test_cases = [
        ("danh sách IP công ty", "Expected: server_thong_tin | ALL"),
        ("ds ip cty", "Expected: server_thong_tin | ALL"),
        ("tất cả server", "Expected: server_thong_tin | ALL"),
        ("IP 10.1.2.15", "Expected: server_thong_tin | 10.1.2.15 (CỤ THỂ)"),
        ("tôi thích ăn gì?", "Expected: so_thich_an_uong | ALL"),
    ]
    
    print("="*80)
    print("TEST CLASSIFY với 'danh sách', 'ds':")
    print("="*80)
    
    for query, expected in test_cases:
        print(f"\n{'='*80}")
        print(f"Query: '{query}'")
        print(f"Expected: {expected}")
        print("-"*80)
        
        fact_key, fact_label, core_term = await call_llm_to_classify(
            llm, query, fact_map
        )
        
        print(f"✅ RESULT:")
        print(f"   fact_key: '{fact_key}'")
        print(f"   fact_label: '{fact_label}'")
        print(f"   core_term: '{core_term}'")
        
        # Verify
        is_list_query = any(kw in query.lower() for kw in ["danh sách", "ds", "tất cả", "?"])
        
        if is_list_query:
            if core_term.upper() == "ALL":
                print("   ✅ ĐÚNG: Câu hỏi tổng hợp → core_term = ALL")
            else:
                print(f"   ❌ SAI: Có từ 'danh sách/ds/tất cả/?' nhưng core_term = '{core_term}'")
        else:
            if core_term.upper() != "ALL":
                print(f"   ✅ ĐÚNG: Câu cụ thể → core_term = '{core_term}'")

if __name__ == "__main__":
    asyncio.run(test_list_questions())
