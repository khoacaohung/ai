"""
Core Logic Package
Modular architecture for business logic
"""

from .context import UserContext
from .helpers import (
    load_user_fact_dict,
    save_user_fact_dict,
    build_rag_filter_from_query,
    call_llm_to_classify,
    detect_shared_intent,
    get_text_splitter,
    timestamp,
    llm_parse_dt,
    parse_when_to_dt,
    _vectorstore_query,
    _vectorstore_get,
    _vectorstore_delete,
    _is_not_text_note,
    _llm_filter_for_deletion
)
from .executor import ToolExecutor
from .engine import CoreLogicEngine, CleanAgentExecutor, process_message_for_user

# Tools will be imported via .tools module

__all__ = [
    'UserContext',
    'load_user_fact_dict',
    'save_user_fact_dict',
    'build_rag_filter_from_query',
    'call_llm_to_classify',
    'detect_shared_intent',
    'get_text_splitter',
    'timestamp',
    'llm_parse_dt',
    'parse_when_to_dt',
    '_vectorstore_query',
    '_vectorstore_get',
    '_vectorstore_delete',
    '_is_not_text_note',
    '_llm_filter_for_deletion',
    'ToolExecutor',
    'CoreLogicEngine',
    'CleanAgentExecutor',
    'process_message_for_user',
]

__version__ = '2.0.0-alpha'
