# core_logic/context.py
# UserContext - Chứa tất cả dependencies cho một user session

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres.vectorstores import PGVector
from dotenv import load_dotenv

from postgres_utils import get_postgres_connection_string
from .helpers import load_user_fact_dict

load_dotenv()

# ============================================================================
# GLOBAL CONFIGURATION
# ============================================================================

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
_PGVECTOR_COLLECTION_NAME = "shared_vectorstore"

# Shared instances (singleton)
_SHARED_VECTORSTORE = None
_EMBEDDINGS = None

# ============================================================================
# USER CONTEXT
# ============================================================================

@dataclass
class UserContext:
    """
    Context chứa tất cả dependencies cho một user session.
    
    Có thể được tạo từ:
    - Chainlit UI: cl.user_session.get(...)
    - API request: request.json[...]
    - CLI/Test: manual initialization
    """
    # User info (required)
    user_email: str
    user_name: str = ""
    is_admin: bool = False
    mode: str = "AGENT"
    
    # LLMs & RAG (will be initialized if None)
    llm_logic: Optional[ChatOpenAI] = None
    llm_vision: Optional[ChatOpenAI] = None
    vectorstore: Optional[PGVector] = None
    embeddings: Optional[OpenAIEmbeddings] = None
    retriever: Optional[Any] = None
    
    # Scheduler for reminders (optional)
    scheduler: Optional[Any] = None
    
    # Chat history
    chat_history: List[dict] = field(default_factory=list)
    
    # Session data (flexible dict for any extra data)
    session_data: Dict[str, Any] = field(default_factory=dict)
    
    # Derived fields
    user_id_str: str = field(init=False)
    user_id_display: str = field(init=False)
    fact_dict: Dict[str, Any] = field(init=False)
    
    def __post_init__(self):
        """Initialize derived fields và lazy init dependencies"""
        self.user_id_str = self.user_email.lower()
        self.user_id_display = self.user_email
        
        # Load user fact dictionary
        self.fact_dict = load_user_fact_dict(self.user_id_str)
        
        # Lazy init LLMs if not provided
        if self.llm_logic is None:
            self.llm_logic = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0,
                api_key=OPENAI_API_KEY
            )
        
        if self.llm_vision is None:
            self.llm_vision = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0,
                api_key=OPENAI_API_KEY
            )
        
        # Lazy init embeddings & vectorstore
        if self.embeddings is None:
            global _EMBEDDINGS
            if _EMBEDDINGS is None:
                _EMBEDDINGS = OpenAIEmbeddings(
                    model="text-embedding-3-small",
                    api_key=OPENAI_API_KEY
                )
            self.embeddings = _EMBEDDINGS
        
        if self.vectorstore is None:
            global _SHARED_VECTORSTORE
            if _SHARED_VECTORSTORE is None:
                connection_string = get_postgres_connection_string()
                _SHARED_VECTORSTORE = PGVector(
                    connection=connection_string,
                    embeddings=self.embeddings,
                    collection_name=_PGVECTOR_COLLECTION_NAME,
                    use_jsonb=True,
                    pre_delete_collection=False,
                )
            self.vectorstore = _SHARED_VECTORSTORE
        
        if self.retriever is None:
            self.retriever = self.vectorstore.as_retriever(search_kwargs={"k": 100})
    
    def get_session_value(self, key: str, default=None):
        """Helper to get value from session_data (tương tự cl.user_session.get)"""
        return self.session_data.get(key, default)
    
    def set_session_value(self, key: str, value: Any):
        """Helper to set value in session_data (tương tự cl.user_session.set)"""
        self.session_data[key] = value
