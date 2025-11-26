"""
Cleanup test data - Xóa tất cả dữ liệu của user test@compare.vn
"""
import psycopg2
from postgres_utils import get_postgres_connection_string

def cleanup():
    conn = psycopg2.connect(get_postgres_connection_string())
    cur = conn.cursor()
    
    # 1. Xóa vectorstore embeddings
    cur.execute("DELETE FROM langchain_pg_embedding WHERE cmetadata->>'user_id' = 'test@compare.vn'")
    embeddings_deleted = cur.rowcount
    print(f"✅ Deleted {embeddings_deleted} embeddings from vectorstore")
    
    # 2. Xóa fact_dict cache
    import os
    user_data_root = os.path.join(os.path.dirname(__file__), "user_data")
    fact_dict_file = os.path.join(user_data_root, "test@compare.vn", "fact_dict.json")
    if os.path.exists(fact_dict_file):
        os.remove(fact_dict_file)
        print(f"✅ Deleted fact_dict cache")
    
    conn.commit()
    cur.close()
    conn.close()
    
    print("\n✅ HOÀN THÀNH - Đã xóa toàn bộ dữ liệu test")

if __name__ == "__main__":
    cleanup()
