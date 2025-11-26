"""
note_manager.py
Module quản lý ghi chú (Notes) - Tách logic ra khỏi Chainlit

Chứa:
- Tìm ghi chú (vector search + LLM filter)
- Xóa ghi chú
- Lưu ghi chú
- Liệt kê ghi chú

KHÔNG dùng cl (chainlit) - chỉ trả về data thuần
"""

import traceback
from typing import List, Dict, Any, Optional
from langchain_openai import ChatOpenAI


def find_notes_by_content(
    vectorstore: Any,
    embeddings: Any,
    llm: ChatOpenAI,
    content_query: str,
    max_results: int = 20
) -> List[Dict[str, str]]:
    """
    Tìm ghi chú theo nội dung (Vector Search + LLM Filter)
    
    Args:
        vectorstore: ChromaDB hoặc PGVector vectorstore
        embeddings: OpenAI embeddings instance
        llm: ChatOpenAI instance để lọc thông minh
        content_query: Nội dung/từ khóa cần tìm
        max_results: Số lượng kết quả tối đa (mặc định 20)
    
    Returns:
        List[Dict]: Danh sách ghi chú [{"id": "...", "content": "..."}]
    """
    try:
        # BƯỚC 1: Vector Search - Tìm gần giống
        query_vector = embeddings.embed_query(content_query)
        
        # Query vectorstore (hỗ trợ cả Chroma và PGVector)
        results = _vectorstore_query(
            vectorstore,
            query_embeddings=[query_vector],
            n_results=max_results,
            include=["documents", "metadatas"]
        )
        
        ids = results.get("ids", [[]])[0]
        docs = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0] if "metadatas" in results else [{}] * len(ids)
        
        if not ids:
            return []
        
        # BƯỚC 2: Lọc bỏ rác (file, image, reminder, etc.)
        candidate_notes = []
        for doc_id, content, metadata in zip(ids, docs, metadatas):
            if not content:
                continue
            
            # Bỏ qua các loại entry không phải note thuần
            if _is_not_text_note(content, metadata):
                continue
            
            # Prefer full content from metadata if available
            display_content = content
            if metadata.get("full_content"):
                display_content = metadata.get("full_content")
            elif metadata.get("original_content"):
                display_content = metadata.get("original_content")
            
            candidate_notes.append({
                "id": doc_id,
                "content": display_content,
                "metadata": metadata
            })
        
        if not candidate_notes:
            return []
        
        # BƯỚC 3: Dùng LLM lọc thông minh
        filtered_notes = _llm_filter_notes(
            llm=llm,
            query=content_query,
            candidates=candidate_notes
        )
        
        print(f"[NoteManager] Tìm thấy {len(filtered_notes)} ghi chú cho: '{content_query}'")
        return filtered_notes
        
    except Exception as e:
        print(f"❌ Lỗi find_notes_by_content: {e}")
        traceback.print_exc()
        return []


def delete_note_by_id(vectorstore: Any, note_id: str, metadata: Dict[str, Any] = None) -> bool:
    """
    Xóa ghi chú theo ID (và xóa chunks nếu là parent_doc)
    
    Args:
        vectorstore: ChromaDB hoặc PGVector vectorstore
        note_id: ID của ghi chú cần xóa
        metadata: Metadata của ghi chú (để check parent_doc/chunks)
    
    Returns:
        bool: True nếu xóa thành công, False nếu thất bại
    """
    try:
        # Xóa khỏi vectorstore
        _delete_from_vectorstore(vectorstore, note_id)
        print(f"[NoteManager] Đã xóa ghi chú ID: {note_id}")
        
        # Nếu là parent_doc, xóa các chunks liên quan
        if metadata and metadata.get("entry_type") == "parent_doc":
            parent_id = metadata.get("parent_id")
            if parent_id:
                print(f"[NoteManager] Đang tìm và xóa chunks của parent_id: {parent_id}")
                # Tìm các chunks có parent_id này
                # Note: _vectorstore_query cần query_embeddings, ta dùng dummy
                import numpy as np
                dummy_vector = np.zeros(1536).tolist()
                
                results = _vectorstore_query(
                    vectorstore,
                    query_embeddings=[dummy_vector],
                    n_results=100, # Giả sử tối đa 100 chunks
                    where={"parent_id": parent_id}
                )
                
                chunk_ids = results.get("ids", [[]])[0]
                if chunk_ids:
                    print(f"[NoteManager] Tìm thấy {len(chunk_ids)} chunks cần xóa.")
                    for cid in chunk_ids:
                        try:
                            _delete_from_vectorstore(vectorstore, cid)
                        except:
                            pass
                    print(f"[NoteManager] Đã xóa {len(chunk_ids)} chunks.")
        
        return True
    except Exception as e:
        print(f"❌ Lỗi delete_note_by_id ({note_id}): {e}")
        traceback.print_exc()
        return False


def save_note(
    vectorstore: Any,
    content: str,
    user_id: str = None,
    fact_key: str = "general",
    fact_label: str = "General",
    timestamp_str: str = None,
    is_shared: bool = False
) -> Optional[str]:
    """
    Lưu ghi chú mới vào vectorstore
    
    Args:
        vectorstore: ChromaDB hoặc PGVector vectorstore
        content: Nội dung ghi chú
        user_id: User ID (email) của người tạo note
        fact_key: Khóa phân loại (mặc định: "general")
        fact_label: Nhãn hiển thị (mặc định: "General")
        timestamp_str: Timestamp (ISO format), nếu None sẽ tự tạo
        is_shared: True = data chung cho tất cả user, False = riêng user (default)
    
    Returns:
        str: ID của ghi chú vừa lưu, None nếu lỗi
    """
    try:
        from datetime import datetime
        import pytz
        
        VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")
        
        if not timestamp_str:
            timestamp_str = datetime.now(VN_TZ).isoformat()
        
        # Vector text để embed
        vector_text = f"{fact_label} | {content}"
        
        # Metadata
        metadata = {
            "fact_key": fact_key,
            "fact_label": fact_label,
            "entry_type": "note",  # Đánh dấu là note thuần
            "timestamp": timestamp_str,
            "original_content": content,
            "is_shared": is_shared
        }
        
        # Thêm user_id (SHARED nếu is_shared=True)
        if is_shared:
            metadata["user_id"] = "SHARED"
        elif user_id:
            metadata["user_id"] = user_id
        
        # Add vào vectorstore
        result = vectorstore.add_texts(
            texts=[vector_text],
            metadatas=[metadata]
        )
        
        note_id = result[0] if result else None
        print(f"[NoteManager] Đã lưu ghi chú ID: {note_id}")
        return note_id
        
    except Exception as e:
        print(f"❌ Lỗi save_note: {e}")
        traceback.print_exc()
        return None


def list_all_notes(
    vectorstore: Any,
    limit: int = 100
) -> List[Dict[str, Any]]:
    """
    Liệt kê tất cả ghi chú (không filter, chỉ loại bỏ file/image/reminder)
    
    Args:
        vectorstore: ChromaDB hoặc PGVector vectorstore
        limit: Số lượng tối đa (mặc định 100)
    
    Returns:
        List[Dict]: Danh sách ghi chú với đầy đủ metadata
    """
    try:
        # Get all documents from vectorstore
        all_data = _get_all_from_vectorstore(vectorstore, limit=limit)
        
        ids = all_data.get("ids", [])
        docs = all_data.get("documents", [])
        metadatas = all_data.get("metadatas", [])
        
        # Filter chỉ lấy notes thuần
        notes = []
        for doc_id, content, metadata in zip(ids, docs, metadatas):
            if not content:
                continue
            
            # Chỉ lấy notes, bỏ qua file/image/reminder
            if _is_not_text_note(content, metadata):
                continue
            
            # Prefer full content from metadata if available (for parent_doc)
            display_content = content
            if metadata.get("full_content"):
                display_content = metadata.get("full_content")
            elif metadata.get("original_content"):
                display_content = metadata.get("original_content")
            
            notes.append({
                "id": doc_id,
                "content": display_content,
                "metadata": metadata
            })
        
        print(f"[NoteManager] Tìm thấy {len(notes)} ghi chú")
        return notes
        
    except Exception as e:
        print(f"❌ Lỗi list_all_notes: {e}")
        traceback.print_exc()
        return []


# ============================================
# PRIVATE HELPER FUNCTIONS
# ============================================

def _is_not_text_note(content: str, metadata: dict) -> bool:
    """
    Kiểm tra xem content có phải là note thuần không
    Trả về True nếu KHÔNG PHẢI note thuần (là file/image/reminder/etc.)
    """
    # Check metadata entry_type
    entry_type = metadata.get("entry_type", "")
    # REMOVED "parent_doc" from exclusion list to allow viewing saved info as notes
    if entry_type in ["file_master", "file_chunk", "reminder", "search_chunk"]:
        return True
    
    # Check content prefix
    prefixes_to_exclude = [
        "[FILE]",
        "[IMAGE]",
        "[REMINDER_",
        "[ERROR_PROCESSING_FILE]",
        "[FILE_UNSUPPORTED]",
        "Trích từ tài liệu:",
        "[WEB_LINK]",
        "Link video YouTube đã lưu:",
        "Link trang web đã lưu:",
        "FACT:"
    ]
    
    for prefix in prefixes_to_exclude:
        if content.startswith(prefix):
            return True
    
    return False


def _llm_filter_notes(
    llm: ChatOpenAI,
    query: str,
    candidates: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Dùng LLM để lọc thông minh các ghi chú candidate
    
    Args:
        llm: ChatOpenAI instance
        query: Câu query của user
        candidates: Danh sách ứng viên [{"id": ..., "content": ...}]
    
    Returns:
        List[Dict]: Danh sách đã lọc
    """
    try:
        if not candidates:
            return []
        
        # Tạo prompt cho LLM
        candidate_list = "\n".join([
            f"- ID: {item['id']}\n  Content: {item['content'][:200]}"
            for item in candidates
        ])
        
        prompt = f"""Bạn là trợ lý thông minh. User muốn tìm ghi chú với yêu cầu: "{query}"

Dưới đây là danh sách ứng viên (đã tìm bằng vector search):

{candidate_list}

Nhiệm vụ: Chỉ liệt kê các ID của ghi chú THỰC SỰ KHỚP với yêu cầu "{query}".
Trả về: Chỉ liệt kê các ID (mỗi ID một dòng), KHÔNG giải thích.

Ví dụ output:
abc123
def456
"""
        
        # Gọi LLM
        response = llm.invoke(prompt)
        llm_output = response.content.strip()
        
        if not llm_output:
            return []
        
        # Parse IDs từ output
        approved_ids = set([
            line.strip() 
            for line in llm_output.split('\n') 
            if line.strip()
        ])
        
        # Filter candidates
        filtered = [
            item for item in candidates 
            if item['id'] in approved_ids
        ]
        
        print(f"[LLM Filter] {len(candidates)} -> {len(filtered)} (Query: '{query}')")
        return filtered
        
    except Exception as e:
        print(f"❌ Lỗi _llm_filter_notes: {e}")
        # Nếu LLM lỗi, trả về danh sách gốc
        return candidates


def _vectorstore_query(
    vectorstore: Any,
    query_embeddings: list,
    n_results: int,
    where: dict = None,
    where_document: dict = None,
    include: list = None
) -> dict:
    """
    Universal vectorstore query - hỗ trợ cả ChromaDB và PGVector
    """
    try:
        # Try ChromaDB API first
        if hasattr(vectorstore, '_collection'):
            return vectorstore._collection.query(
                query_embeddings=query_embeddings,
                n_results=n_results,
                where=where,
                where_document=where_document,
                include=include or ["documents", "metadatas"]
            )
        else:
            # PGVector API - use similarity search
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                query_vector = query_embeddings[0] if isinstance(query_embeddings, list) else query_embeddings
                
                results_with_scores = vectorstore.similarity_search_with_score_by_vector(
                    embedding=query_vector,
                    k=n_results,
                    filter=where
                )
                
                # Convert to ChromaDB-like format
                ids = []
                documents = []
                metadatas = []
                
                for doc, score in results_with_scores:
                    # Ưu tiên lấy ID từ doc.id (nếu có), sau đó đến metadata, cuối cùng là hash
                    doc_id = getattr(doc, 'id', None) or doc.metadata.get('id') or str(hash(doc.page_content))
                    ids.append(doc_id)
                    documents.append(doc.page_content)
                    metadatas.append(doc.metadata)
                
                return {
                    "ids": [ids],
                    "documents": [documents],
                    "metadatas": [metadatas]
                }
    except Exception as e:
        print(f"❌ Lỗi _vectorstore_query: {e}")
        return {"ids": [[]], "documents": [[]], "metadatas": [[]]}


def _delete_from_vectorstore(vectorstore: Any, doc_id: str):
    """
    Xóa document từ vectorstore (hỗ trợ cả ChromaDB và PGVector)
    """
    try:
        if hasattr(vectorstore, '_collection'):
            # ChromaDB
            vectorstore._collection.delete(ids=[doc_id])
        else:
            # PGVector - cần delete qua SQL
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                # PGVector delete by id
                vectorstore.delete([doc_id])
    except Exception as e:
        print(f"❌ Lỗi _delete_from_vectorstore ({doc_id}): {e}")
        raise


def _get_all_from_vectorstore(vectorstore: Any, limit: int = 100) -> dict:
    """
    Lấy tất cả documents từ vectorstore
    """
    try:
        if hasattr(vectorstore, '_collection'):
            # ChromaDB
            result = vectorstore._collection.get(
                limit=limit,
                include=["documents", "metadatas"]
            )
            return result
        else:
            # PGVector - get all via similarity search with dummy vector
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                # Create a dummy embedding
                import numpy as np
                dummy_vector = np.zeros(1536).tolist()  # OpenAI embedding dimension
                
                results = vectorstore.similarity_search_by_vector(
                    embedding=dummy_vector,
                    k=limit
                )
                
                ids = []
                documents = []
                metadatas = []
                
                for doc in results:
                    # Ưu tiên lấy ID từ doc.id (nếu có), sau đó đến metadata, cuối cùng là hash
                    doc_id = getattr(doc, 'id', None) or doc.metadata.get('id') or str(hash(doc.page_content))
                    ids.append(doc_id)
                    documents.append(doc.page_content)
                    metadatas.append(doc.metadata)
                
                return {
                    "ids": ids,
                    "documents": documents,
                    "metadatas": metadatas
                }
    except Exception as e:
        print(f"❌ Lỗi _get_all_from_vectorstore: {e}")
        return {"ids": [], "documents": [], "metadatas": []}
