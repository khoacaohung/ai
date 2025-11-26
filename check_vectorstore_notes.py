"""
Kiểm tra ghi chú trong PostgreSQL vectorstore
"""
import os
from dotenv import load_dotenv
from langchain_postgres.vectorstores import PGVector
from langchain_openai import OpenAIEmbeddings
from postgres_utils import get_postgres_connection_string

load_dotenv()

# Init
embeddings = OpenAIEmbeddings(model='text-embedding-3-small')
vs = PGVector(
    connection=get_postgres_connection_string(),
    embeddings=embeddings,
    collection_name='user_memory',
    use_jsonb=True
)

# Query notes của user
user_email = "onsm@oshima.vn"

print(f"🔍 Kiểm tra ghi chú của user: {user_email}")
print("="*60)

try:
    # Get all notes
    results = vs.similarity_search(
        "", 
        k=100,
        filter={"user_id": user_email}
    )
    
    print(f"\n📊 Tổng số ghi chú: {len(results)}")
    
    if results:
        print("\n📝 Danh sách ghi chú (10 đầu tiên):")
        print("-"*60)
        
        for i, doc in enumerate(results[:10], 1):
            meta = doc.metadata
            fact_label = meta.get('fact_label', 'N/A')
            fact_key = meta.get('fact_key', 'N/A')
            entry_type = meta.get('entry_type', 'N/A')
            timestamp = meta.get('timestamp', 'N/A')[:19] if meta.get('timestamp') else 'N/A'
            
            preview = doc.page_content[:100]
            
            print(f"\n{i}. [{entry_type}] {fact_label} ({fact_key})")
            print(f"   📅 {timestamp}")
            print(f"   📄 {preview}...")
    else:
        print("\n✅ KHÔNG CÓ GHI CHÚ!")
        
except Exception as e:
    print(f"\n❌ Lỗi: {e}")
    import traceback
    traceback.print_exc()
