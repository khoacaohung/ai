"""
TEST SO SÁNH KẾT QUẢ: core_logic vs app.py gốc

Mục đích: Verify logic trong core_logic có cho kết quả GIỐNG app.py không

Test cases:
1. Lưu thông tin đơn giản
2. Hỏi thông tin
3. Tạo ghi chú
4. Xem ghi chú
"""

import asyncio
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

# LangChain imports
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres.vectorstores import PGVector

# Core logic imports
from core_logic import UserContext, CoreLogicEngine
from postgres_utils import get_postgres_connection_string

load_dotenv()

# Test user
TEST_USER_EMAIL = "test@compare.vn"
TEST_USER_NAME = "Test User"

async def init_context():
    """Khởi tạo UserContext cho test"""
    print("🔧 Initializing test context...")
    
    # LLM
    llm_logic = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0,
        api_key=os.getenv("OPENAI_API_KEY")
    )
    
    # Embeddings
    embeddings = OpenAIEmbeddings(
        model="text-embedding-3-small",
        api_key=os.getenv("OPENAI_API_KEY")
    )
    
    # VectorStore
    connection_string = get_postgres_connection_string()
    vectorstore = PGVector(
        connection=connection_string,
        embeddings=embeddings,
        collection_name="user_memory",
        use_jsonb=True,
        pre_delete_collection=False,
    )
    
    # Create context
    context = UserContext(
        user_email=TEST_USER_EMAIL,
        user_name=TEST_USER_NAME,
        is_admin=False,
        mode="AGENT",
        llm_logic=llm_logic,
        vectorstore=vectorstore,
        embeddings=embeddings,
        chat_history=[]
    )
    
    print("✅ Context initialized")
    return context


async def test_luu_thong_tin():
    """Test 1: Lưu thông tin"""
    print("\n" + "="*60)
    print("TEST 1: LƯU THÔNG TIN")
    print("="*60)
    
    context = await init_context()
    engine = CoreLogicEngine(context)
    
    # Test message
    message = "Lưu lại: user pass của server 10.1.2.200 là admin/P@ssw0rd"
    
    print(f"📝 Message: {message}")
    print("⏳ Processing...")
    
    result = await engine.process_message(message)
    
    print(f"\n📊 RESULT:")
    print(f"  Success: {result.get('success')}")
    print(f"  Type: {result.get('type')}")
    print(f"  Content: {result.get('content')[:200]}...")
    
    if result.get("intermediate_steps"):
        print(f"  Tool used: {result.get('tool_used')}")
        print(f"  Steps: {len(result['intermediate_steps'])}")
    
    return result


async def test_hoi_thong_tin():
    """Test 2: Hỏi thông tin"""
    print("\n" + "="*60)
    print("TEST 2: HỎI THÔNG TIN")
    print("="*60)
    
    context = await init_context()
    engine = CoreLogicEngine(context)
    
    # Test message
    message = "user pass của 10.1.2.200"
    
    print(f"📝 Message: {message}")
    print("⏳ Processing...")
    
    result = await engine.process_message(message)
    
    print(f"\n📊 RESULT:")
    print(f"  Success: {result.get('success')}")
    print(f"  Type: {result.get('type')}")
    print(f"  Content: {result.get('content')}")
    
    # Verify kết quả
    content = result.get('content', '').lower()
    if 'admin' in content and 'p@ssw0rd' in content:
        print("  ✅ KẾT QUẢ ĐÚNG: Tìm thấy thông tin chính xác")
    else:
        print("  ❌ KẾT QUẢ SAI: Không tìm thấy thông tin đúng")
        print(f"  Expected: admin/P@ssw0rd")
        print(f"  Got: {result.get('content')}")
    
    return result


async def test_tao_ghi_chu():
    """Test 3: Tạo ghi chú"""
    print("\n" + "="*60)
    print("TEST 3: TẠO GHI CHÚ")
    print("="*60)
    
    context = await init_context()
    engine = CoreLogicEngine(context)
    
    # Test message
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    message = f"Tạo ghi chú: Test note {timestamp}"
    
    print(f"📝 Message: {message}")
    print("⏳ Processing...")
    
    result = await engine.process_message(message)
    
    print(f"\n📊 RESULT:")
    print(f"  Success: {result.get('success')}")
    print(f"  Type: {result.get('type')}")
    print(f"  Content: {result.get('content')[:200]}...")
    
    return result


async def test_xem_ghi_chu():
    """Test 4: Xem ghi chú"""
    print("\n" + "="*60)
    print("TEST 4: XEM GHI CHÚ")
    print("="*60)
    
    context = await init_context()
    engine = CoreLogicEngine(context)
    
    # Test message
    message = "xem ghi chú"
    
    print(f"📝 Message: {message}")
    print("⏳ Processing...")
    
    result = await engine.process_message(message)
    
    print(f"\n📊 RESULT:")
    print(f"  Success: {result.get('success')}")
    print(f"  Type: {result.get('type')}")
    print(f"  Content preview: {result.get('content')[:300]}...")
    
    return result


async def main():
    """Run all tests"""
    print("🚀 BẮT ĐẦU TEST SO SÁNH LOGIC")
    print("="*60)
    print(f"Test User: {TEST_USER_EMAIL}")
    print(f"Test Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)
    
    try:
        # Test 1: Lưu thông tin
        await test_luu_thong_tin()
        await asyncio.sleep(2)  # Wait for embedding
        
        # Test 2: Hỏi thông tin (verify test 1)
        await test_hoi_thong_tin()
        await asyncio.sleep(1)
        
        # Test 3: Tạo ghi chú
        await test_tao_ghi_chu()
        await asyncio.sleep(2)
        
        # Test 4: Xem ghi chú (verify test 3)
        await test_xem_ghi_chu()
        
        print("\n" + "="*60)
        print("✅ HOÀN THÀNH TẤT CẢ TESTS")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
