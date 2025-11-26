"""
Check số lượng parent_doc trong database
"""
import os
from dotenv import load_dotenv
from langchain_postgres.vectorstores import PGVector
from langchain_openai import OpenAIEmbeddings
from postgres_utils import get_postgres_connection_string

load_dotenv()

user_email = "onsm@oshima.vn"

# Init vectorstore
embeddings = OpenAIEmbeddings(model='text-embedding-3-small')
vs = PGVector(
    connection=get_postgres_connection_string(),
    embeddings=embeddings,
    collection_name='user_memory',
    use_jsonb=True
)

# Query với filter
try:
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
            collection_id = row['uuid']
            
            # Count parent_doc with server_thong_tin
            cur.execute("""
                SELECT 
                    cmetadata->>'entry_type' as entry_type,
                    cmetadata->>'fact_key' as fact_key,
                    COUNT(*) as count
                FROM langchain_pg_embedding
                WHERE collection_id = %s 
                AND cmetadata->>'user_id' = %s
                AND cmetadata->>'fact_key' = 'server_thong_tin'
                GROUP BY cmetadata->>'entry_type', cmetadata->>'fact_key'
            """, (collection_id, user_email))
            
            results = cur.fetchall()
            
            print("="*60)
            print(f"THỐNG KÊ fact_key='server_thong_tin':")
            print("="*60)
            
            for row in results:
                print(f"{row['entry_type']}: {row['count']} items")
            
            # Get sample parent_doc
            print("\n" + "="*60)
            print("SAMPLE PARENT_DOC:")
            print("="*60)
            
            cur.execute("""
                SELECT 
                    cmetadata->>'parent_id' as parent_id,
                    LEFT(cmetadata->>'full_content', 100) as content_preview,
                    cmetadata->>'timestamp' as timestamp
                FROM langchain_pg_embedding
                WHERE collection_id = %s 
                AND cmetadata->>'user_id' = %s
                AND cmetadata->>'fact_key' = 'server_thong_tin'
                AND cmetadata->>'entry_type' = 'parent_doc'
                LIMIT 5
            """, (collection_id, user_email))
            
            results = cur.fetchall()
            
            for idx, row in enumerate(results, 1):
                print(f"\n{idx}. Parent ID: {row['parent_id']}")
                print(f"   Preview: {row['content_preview']}...")
                print(f"   Timestamp: {row['timestamp']}")

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
