"""
Test build_rag_filter logic
"""
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from core_logic import UserContext, CoreLogicEngine
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres.vectorstores import PGVector
from postgres_utils import get_postgres_connection_string

def test_build_rag_filter():
    """Test _build_rag_filter_from_query với các queries khác nhau"""
    
    # Create dummy context
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    vs = PGVector(
        connection=get_postgres_connection_string(),
        embeddings=embeddings,
        collection_name="user_memory",
        use_jsonb=True
    )
    
    ctx = UserContext(
        user_email="test@test.com",
        user_name="Test",
        is_admin=False,
        mode="AGENT",
        llm_logic=llm,
        vectorstore=vs,
        embeddings=embeddings,
        chat_history=[]
    )
    
    engine = CoreLogicEngine(ctx)
    
    test_cases = [
        ("danh sách IP công ty", "Expected: None (TEXT query, không lọc file)"),
        ("ds ip cty", "Expected: None (TEXT query)"),
        ("danh sách file trong du lịch", "Expected: file_master (có từ 'file')"),
        ("tất cả ảnh", "Expected: file_master (có từ 'ảnh')"),
        ("xem file word", "Expected: word + file_master"),
        ("IP 10.1.2.15", "Expected: None (query cụ thể)"),
    ]
    
    print("="*80)
    print("TEST _build_rag_filter_from_query")
    print("="*80)
    
    for query, expected in test_cases:
        print(f"\n{'='*80}")
        print(f"Query: '{query}'")
        print(f"Expected: {expected}")
        print("-"*80)
        
        result = engine._build_rag_filter_from_query(query)
        
        print(f"✅ RESULT: {result}")
        
        if "IP" in query and "danh sách" in query:
            if result is None:
                print("   ✅ ĐÚNG: Không lọc file cho query về IP/password")
            else:
                print("   ❌ SAI: Đang lọc file cho TEXT query!")
        elif "file" in query.lower() or "ảnh" in query.lower():
            if result is not None:
                print("   ✅ ĐÚNG: Lọc file_master khi có từ khóa file/ảnh")
            else:
                print("   ❌ SAI: Không lọc file khi có từ khóa file/ảnh!")

if __name__ == "__main__":
    test_build_rag_filter()
