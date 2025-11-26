"""
Direct test of luu_thong_tin to see debug output
"""
import asyncio
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres.vectorstores import PGVector

# Force fresh import
import sys
for mod in list(sys.modules.keys()):
    if mod.startswith('core_logic'):
        del sys.modules[mod]

from core_logic import UserContext
from core_logic.tools.rag_tools import execute_luu_thong_tin
from postgres_utils import get_postgres_connection_string

load_dotenv()

async def main():
    # Setup
    user_id = "onsm@oshima.vn"
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    
    # PGVector
    connection_string = get_postgres_connection_string()
    vectorstore = PGVector(
        connection=connection_string,
        embeddings=embeddings,
        collection_name="user_memory",
        use_jsonb=True,
    )
    
    # Context
    ctx = UserContext(
        user_email=user_id,
        llm_logic=llm,
        vectorstore=vectorstore,
        embeddings=embeddings
    )
    
    print("="*60)
    print("TEST: Lưu note và xem debug output")
    print("="*60)
    
    result = await execute_luu_thong_tin(
        ctx=ctx,
        noi_dung="tôi thích ăn tempura"
    )
    
    print("\n" + "="*60)
    print("RESULT:")
    print("="*60)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())
