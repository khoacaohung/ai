# test_rag_search.py - Test RAG search với câu hỏi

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
query = 'tôi thích ăn gì'

where_filter = {
    "$and": [
        {
            "$or": [
                {"user_id": user_email},
                {"user_id": "SHARED"}
            ]
        },
        {"entry_type": "parent_doc"}
    ]
}

print(f'=== RAG SEARCH TEST ===')
print(f'Query: "{query}"')
print(f'User: {user_email}')
print()

# Search with k=10
results = vectorstore.similarity_search(query, k=10, filter=where_filter)

print(f'Found {len(results)} documents')
print()

for i, doc in enumerate(results, 1):
    content = doc.page_content
    metadata = doc.metadata
    
    print(f'{i}. Content: {content}')
    print(f'   Metadata: fact_label={metadata.get("fact_label")}, entry_type={metadata.get("entry_type")}')
    print(f'   Timestamp: {metadata.get("timestamp", "N/A")[:19]}')
    print()
