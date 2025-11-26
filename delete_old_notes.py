# delete_old_notes.py - Xóa notes cũ (entry_type: note)

from langchain_postgres.vectorstores import PGVector
from langchain_openai import OpenAIEmbeddings
from postgres_utils import get_postgres_connection_string
from dotenv import load_dotenv

load_dotenv()

# Init
conn_str = get_postgres_connection_string()
embeddings = OpenAIEmbeddings(model='text-embedding-3-small')
vectorstore = PGVector(
    connection=conn_str,
    embeddings=embeddings,
    collection_name='user_memory',
    use_jsonb=True
)

user_email = 'onsm@oshima.vn'

# Get all notes with entry_type: "note"
where_filter = {
    "$and": [
        {"user_id": user_email},
        {"entry_type": "note"}
    ]
}

print(f'Searching for notes with entry_type="note" for user: {user_email}')
results = vectorstore.similarity_search('test', k=100, filter=where_filter)

print(f'Found {len(results)} documents to delete')

if results:
    # Delete by getting IDs
    # Get underlying collection to access delete method
    from langchain_postgres.vectorstores import PGVector
    import psycopg
    
    conn = psycopg.connect(conn_str)
    cursor = conn.cursor()
    
    for doc in results:
        # Try to get ID from metadata
        if hasattr(doc, 'metadata') and 'id' in doc.metadata:
            doc_id = doc.metadata['id']
        elif hasattr(doc, 'id'):
            doc_id = doc.id
        else:
            print(f'Cannot find ID for doc: {doc.page_content[:50]}')
            continue
        
        print(f'Deleting: {doc_id} - {doc.page_content[:100]}')
        
        # Delete from vectorstore
        try:
            cursor.execute(
                f"DELETE FROM langchain_pg_embedding WHERE cmetadata->>'id' = %s",
                (doc_id,)
            )
        except Exception as e:
            print(f'Error deleting {doc_id}: {e}')
    
    conn.commit()
    cursor.close()
    conn.close()
    print(f'\nDeleted {len(results)} old notes')
else:
    print('No notes to delete')
