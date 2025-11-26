# check_notes.py - Kiểm tra tất cả notes trong DB

from langchain_postgres.vectorstores import PGVector
from langchain_openai import OpenAIEmbeddings
from postgres_utils import get_postgres_connection_string
import os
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

# Query all notes for user - KHÔNG FILTER entry_type
user_email = 'onsm@oshima.vn'
where_filter = {
    "$or": [
        {"user_id": user_email},
        {"user_id": "SHARED"}
    ]
}

print('=== QUERYING ALL NOTES ===')
print(f'User: {user_email}')
print(f'Filter: {where_filter}')
print()

# Get all - tăng k lên 200
results = vectorstore.similarity_search('test query', k=200, filter=where_filter)

print(f'Found {len(results)} documents')
print()

# Group by entry_type
from collections import defaultdict
by_type = defaultdict(list)
for doc in results:
    entry_type = doc.metadata.get('entry_type', 'NO_TYPE')
    by_type[entry_type].append(doc)

print('=== SUMMARY BY ENTRY_TYPE ===')
for etype, docs in by_type.items():
    print(f'{etype}: {len(docs)} documents')
print()

for i, doc in enumerate(results, 1):
    content = doc.page_content[:200]
    metadata = doc.metadata
    user_id = metadata.get('user_id', 'N/A')
    fact_label = metadata.get('fact_label', 'N/A')
    fact_key = metadata.get('fact_key', 'N/A')
    entry_type = metadata.get('entry_type', 'N/A')
    timestamp = metadata.get('timestamp', 'N/A')[:16]
    
    print(f'{i}. [{fact_label}] {content}')
    print(f'   User: {user_id} | Type: {entry_type} | Key: {fact_key} | Time: {timestamp}')
    print()
