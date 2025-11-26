# -*- coding: utf-8 -*-
"""
TEST SHARED DATA - Direct function call test
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import asyncio
from core_logic import UserContext, ToolExecutor
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres.vectorstores import PGVector
import os

async def test_shared_note():
    """Test lưu và query shared note"""
    
    # Setup vectorstore (PGVector)
    connection_string = os.getenv("POSTGRES_CONNECTION_STRING", 
                                  "postgresql+psycopg://postgres:postgres@localhost:5432/vectordb")
    collection_name = "my_docs"
    
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    vectorstore = PGVector(
        embeddings=embeddings,
        collection_name=collection_name,
        connection=connection_string,
        use_jsonb=True
    )
    
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    
    # User 1 context
    ctx1 = UserContext(
        user_email="onsm@oshima.vn",
        user_name="User 1",
        is_admin=False,
        llm_logic=llm,
        llm_vision=llm,
        vectorstore=vectorstore,
        embeddings=embeddings,
        chat_history=[]
    )
    
    executor1 = ToolExecutor(ctx1)
    
    # TEST 1: Lưu shared note
    print("="*70)
    print("TEST 1: Lưu shared note (User 1)")
    print("="*70)
    
    result = await executor1.execute_tao_ghi_chu(
        content="Quy định công ty: Giờ làm việc từ 8h-17h30, nghỉ trưa 12h-13h30",
        is_shared=True
    )
    
    print(f"✅ Result: {result}")
    
    if result.get("is_shared"):
        print("✅ PASS: Note được lưu với is_shared=True")
    else:
        print("❌ FAIL: is_shared không được set")
    
    # Đợi index
    print("\n⏳ Chờ 3 giây để vectorstore index...")
    await asyncio.sleep(3)
    
    # TEST 2: User 2 query shared data
    print("\n" + "="*70)
    print("TEST 2: User 2 query shared data")
    print("="*70)
    
    ctx2 = UserContext(
        user_email="test_user_2@oshima.vn",
        user_name="User 2",
        is_admin=False,
        llm_logic=llm,
        llm_vision=llm,
        vectorstore=vectorstore,
        embeddings=embeddings,
        chat_history=[]
    )
    
    executor2 = ToolExecutor(ctx2)
    
    result2 = await executor2.execute_hoi_thong_tin(
        cau_hoi="Giờ làm việc công ty là mấy giờ?"
    )
    
    print(f"✅ Result: {result2.get('content')}")
    
    if "8h" in result2.get('content', '') or "17h30" in result2.get('content', ''):
        print("✅ PASS: User 2 truy cập được shared data")
    else:
        print("❌ FAIL: User 2 không thấy shared data")
    
    # TEST 3: Xem ghi chú (bao gồm shared)
    print("\n" + "="*70)
    print("TEST 3: User 2 xem ghi chú (bao gồm shared)")
    print("="*70)
    
    result3 = await executor2.execute_xem_ghi_chu(include_shared=True)
    
    print(f"✅ Found {result3.get('total', 0)} notes")
    
    shared_count = sum(1 for note in result3.get('notes', []) if note.get('is_shared'))
    print(f"✅ Shared notes: {shared_count}")
    
    if shared_count > 0:
        print("✅ PASS: Shared notes được hiển thị")
    else:
        print("❌ FAIL: Không có shared notes")

if __name__ == "__main__":
    asyncio.run(test_shared_note())
