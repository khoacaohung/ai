"""
Test GPT classify với câu hỏi tổng hợp
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from core_logic.helpers import call_llm_to_classify, load_user_fact_dict
from langchain_openai import ChatOpenAI

async def test_general_questions():
    """Test câu hỏi tổng hợp - phải trả về core_query_term = ALL"""
    
    user_id = "onsm@oshima.vn"
    fact_map = load_user_fact_dict(user_id)
    
    # Setup LLM
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0
    )
    
    print("="*80)
    print("FACT MAP HIỆN TẠI:")
    print("="*80)
    for key, value in fact_map.items():
        print(f"  '{key}': {value}")
    
    # Test cases
    test_cases = [
        ("tôi thích ăn gì?", "Expected: so_thich_an_uong | ALL"),
        ("tôi thích ăn gì", "Expected: so_thich_an_uong | ALL"),
        ("xem tất cả sở thích ăn uống", "Expected: so_thich_an_uong | ALL"),
        ("tôi thích ăn cá", "Expected: so_thich_an_uong | ăn cá (CỤ THỂ)"),
    ]
    
    print("\n" + "="*80)
    print("TEST CLASSIFY:")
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
        if "?" in query or "tất cả" in query or "xem" in query:
            if core_term.upper() == "ALL":
                print("   ✅ ĐÚNG: Câu hỏi tổng hợp → core_term = ALL")
            else:
                print(f"   ❌ SAI: Câu hỏi tổng hợp nhưng core_term = '{core_term}'")
        else:
            if core_term.upper() != "ALL":
                print(f"   ✅ ĐÚNG: Câu cụ thể → core_term = '{core_term}'")
            else:
                print(f"   ❌ SAI: Câu cụ thể nhưng core_term = ALL")

if __name__ == "__main__":
    asyncio.run(test_general_questions())
