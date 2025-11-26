"""
Xóa tất cả ghi chú của user trong PostgreSQL vectorstore
"""
import os
from dotenv import load_dotenv
from langchain_postgres.vectorstores import PGVector
from langchain_openai import OpenAIEmbeddings
from postgres_utils import get_postgres_connection_string

load_dotenv()

def delete_user_notes(user_email: str):
    """Xóa tất cả ghi chú của user"""
    
    print(f"🗑️ Xóa ghi chú của user: {user_email}")
    print("="*60)
    
    # Init vectorstore
    embeddings = OpenAIEmbeddings(model='text-embedding-3-small')
    vs = PGVector(
        connection=get_postgres_connection_string(),
        embeddings=embeddings,
        collection_name='user_memory',
        use_jsonb=True
    )
    
    # Check current count
    try:
        before_results = vs.similarity_search(
            "", 
            k=1000,
            filter={"user_id": user_email}
        )
        count_before = len(before_results)
        
        print(f"📊 Số ghi chú TRƯỚC KHI XÓA: {count_before}")
        
        if count_before == 0:
            print("\n✅ Không có ghi chú nào để xóa!")
            return
        
        # Delete using PostgreSQL directly
        # PGVector không có delete by filter, phải dùng SQL
        import psycopg
        from psycopg.rows import dict_row
        
        conn_string = get_postgres_connection_string()
        
        with psycopg.connect(conn_string, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                # Get collection UUID
                cur.execute("""
                    SELECT uuid FROM langchain_pg_collection 
                    WHERE name = 'user_memory'
                """)
                row = cur.fetchone()
                if not row:
                    print("❌ Không tìm thấy collection 'user_memory'")
                    return
                
                collection_id = row['uuid']
                
                # Delete all entries for this user
                cur.execute("""
                    DELETE FROM langchain_pg_embedding
                    WHERE collection_id = %s 
                    AND cmetadata->>'user_id' = %s
                """, (collection_id, user_email))
                
                deleted_count = cur.rowcount
                conn.commit()
                
                print(f"✅ Đã xóa {deleted_count} ghi chú!")
        
        # Verify
        after_results = vs.similarity_search(
            "", 
            k=1000,
            filter={"user_id": user_email}
        )
        count_after = len(after_results)
        
        print(f"📊 Số ghi chú SAU KHI XÓA: {count_after}")
        
        if count_after == 0:
            print("\n🎉 ĐÃ XÓA SẠCH TẤT CẢ GHI CHÚ!")
        else:
            print(f"\n⚠️ Còn {count_after} ghi chú chưa xóa được!")
            
    except Exception as e:
        print(f"\n❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    user_email = "onsm@oshima.vn"
    
    print("⚠️ WARNING: Sẽ xóa TẤT CẢ ghi chú của user!")
    confirm = input(f"Xác nhận xóa ghi chú của {user_email}? (yes/no): ")
    
    if confirm.lower() == "yes":
        delete_user_notes(user_email)
        print("\n" + "="*60)
        print("✅ HOÀN TẤT!")
        print("Bây giờ có thể test lại trên Chainlit!")
    else:
        print("\n❌ Đã hủy!")
