"""
Test để debug call_llm_to_classify()
"""
import asyncio
from core_logic.helpers import call_llm_to_classify, _CLASSIFY_CACHE
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

load_dotenv()

async def main():
    # Clear cache first
    _CLASSIFY_CACHE.clear()
    print("✅ Cache cleared\n")
    
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    
    # Test classification
    test_questions = [
        "tôi thích ăn phở bò",
        "tôi chỉ thích ăn bánh",
        "tôi thích ăn gì?",
    ]
    
    print("=== Testing call_llm_to_classify ===\n")
    
    for q in test_questions:
        print(f"Question: {q}")
        fact_key, fact_label, core_term = await call_llm_to_classify(
            llm=llm,
            question=q,
            fact_map={}
        )
        print(f"  → fact_key: {fact_key}")
        print(f"  → fact_label: {fact_label}")
        print(f"  → core_query_term: {core_term}")
        print()

if __name__ == "__main__":
    asyncio.run(main())
