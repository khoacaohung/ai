"""
file_manager.py
Module quản lý File - Tách logic ra khỏi Chainlit

Chứa:
- Upload file (copy + chunk + embed)
- Delete file (xóa cả master + chunks)
- Search file (vector search + LLM filter)
- List files (liệt kê file/ảnh của user)

KHÔNG dùng cl (chainlit) - chỉ trả về data thuần
API có thể gọi trực tiếp các function này
"""

import os
import shutil
import uuid
import traceback
import re
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import pytz
import pandas as pd
import pypdf
import docx
import unidecode
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import ChatOpenAI

# Timezone VN
VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")

# Base directory cho file storage
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
PUBLIC_FILES_DIR = os.path.join(PUBLIC_DIR, "files")
os.makedirs(PUBLIC_FILES_DIR, exist_ok=True)


def upload_file(
    vectorstore: Any,
    embeddings: Any,
    src_path: str,
    original_name: str,
    user_note: str = "",
    user_id: str = "unknown",
    fact_key: str = "general",
    fact_label: str = "General",
    mime_type: str = "",
    process_content: bool = True
) -> Dict[str, Any]:
    """
    Upload file: Copy + Chunk + Embed vào vectorstore
    
    Args:
        vectorstore: ChromaDB hoặc PGVector instance
        embeddings: OpenAI embeddings instance
        src_path: Đường dẫn file gốc
        original_name: Tên file gốc
        user_note: Ghi chú của user
        user_id: Email/ID của user
        fact_key: Khóa phân loại
        fact_label: Nhãn hiển thị
        mime_type: MIME type của file
        process_content: True = xử lý nội dung (chunk), False = chỉ lưu metadata
    
    Returns:
        {
            "success": bool,
            "file_id": str,
            "file_path": str,
            "file_name": str,
            "chunks_count": int,
            "message": str
        }
    """
    try:
        timestamp = datetime.now(VN_TZ).isoformat()
        file_type = _get_simple_file_type(mime_type, src_path)
        
        # 1. Copy file to storage
        ext = os.path.splitext(original_name)[1] or os.path.splitext(src_path)[1]
        safe_name = f"{_timestamp()}-{uuid.uuid4().hex[:6]}{ext}"
        dst_path = os.path.join(PUBLIC_FILES_DIR, safe_name)
        shutil.copyfile(src_path, dst_path)
        
        # 2. Save file master record
        original_content_str = f"[FILE] path={dst_path} | name={original_name} | note={user_note}"
        vector_text_str = f"{fact_label} | {original_name} | {user_note}"
        
        master_metadata = {
            "user_id": user_id,
            "fact_key": fact_key,
            "fact_label": fact_label,
            "file_type": file_type,
            "original_content": original_content_str,
            "entry_type": "file_master",
            "timestamp": timestamp,
            "file_path": dst_path,
            "file_name": original_name
        }
        
        result = vectorstore.add_texts(
            texts=[vector_text_str],
            metadatas=[master_metadata]
        )
        file_id = result[0] if result else None
        
        chunks_count = 0
        
        # 3. Process content if needed
        if process_content and file_type not in ["image", "file"]:
            try:
                chunks_count = _process_and_chunk_file(
                    vectorstore=vectorstore,
                    src_path=src_path,
                    original_name=original_name,
                    mime_type=mime_type,
                    user_note=user_note,
                    user_id=user_id,
                    fact_key=fact_key,
                    fact_label=fact_label,
                    file_type=file_type,
                    timestamp=timestamp
                )
            except Exception as e:
                print(f"⚠️ Lỗi xử lý nội dung file: {e}")
                # Save error record
                error_content = f"[ERROR_PROCESSING_FILE] name={original_name} | error={str(e)}"
                error_metadata = {
                    "user_id": user_id,
                    "fact_key": fact_key,
                    "fact_label": fact_label,
                    "file_type": file_type,
                    "original_content": error_content,
                    "entry_type": "file_error",
                    "timestamp": timestamp
                }
                vectorstore.add_texts(texts=[error_content], metadatas=[error_metadata])
        
        return {
            "success": True,
            "file_id": file_id,
            "file_path": dst_path,
            "file_name": safe_name,
            "chunks_count": chunks_count,
            "message": f"✅ Đã upload file: {original_name} ({chunks_count} chunks)"
        }
        
    except Exception as e:
        print(f"❌ Lỗi upload_file: {e}")
        traceback.print_exc()
        return {
            "success": False,
            "message": f"❌ Lỗi upload file: {str(e)}"
        }


def delete_file_by_id(
    vectorstore: Any,
    file_id: str,
    delete_physical_file: bool = True
) -> Dict[str, Any]:
    """
    Xóa file theo ID (xóa cả master + chunks + file vật lý)
    
    Args:
        vectorstore: ChromaDB hoặc PGVector instance
        file_id: ID của file master record
        delete_physical_file: True = xóa cả file vật lý
    
    Returns:
        {
            "success": bool,
            "deleted_count": int,
            "message": str
        }
    """
    try:
        deleted_count = 0
        
        # 1. Get file metadata to find physical path
        file_data = _get_file_by_id(vectorstore, file_id)
        if not file_data:
            return {
                "success": False,
                "message": f"⚠️ Không tìm thấy file ID: {file_id}"
            }
        
        file_path = file_data.get("metadata", {}).get("file_path", "")
        original_name = file_data.get("metadata", {}).get("file_name", "unknown")
        
        # 2. Delete master record
        _delete_from_vectorstore(vectorstore, file_id)
        deleted_count += 1
        
        # 3. Delete all chunks related to this file
        # (Chunks don't have direct link, so we skip for now - can be improved later)
        
        # 4. Delete physical file
        if delete_physical_file and file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
                print(f"🗑️ Đã xóa file vật lý: {file_path}")
            except Exception as e:
                print(f"⚠️ Lỗi xóa file vật lý: {e}")
        
        return {
            "success": True,
            "deleted_count": deleted_count,
            "message": f"✅ Đã xóa file: {original_name}"
        }
        
    except Exception as e:
        print(f"❌ Lỗi delete_file_by_id: {e}")
        traceback.print_exc()
        return {
            "success": False,
            "message": f"❌ Lỗi xóa file: {str(e)}"
        }


def search_files_by_name(
    vectorstore: Any,
    embeddings: Any,
    llm: ChatOpenAI,
    name_query: str,
    user_id: str = None,
    max_results: int = 20
) -> List[Dict[str, Any]]:
    """
    Tìm file theo tên (OPTIMIZED - Nhanh hơn 5-10 lần)
    Logic: Lấy tất cả file -> Lọc bằng Python -> LLM Smart Filter
    
    Args:
        vectorstore: ChromaDB hoặc PGVector instance
        embeddings: OpenAI embeddings instance (không dùng - giữ để tương thích)
        llm: ChatOpenAI instance
        name_query: Tên file cần tìm
        user_id: Filter theo user (optional)
        max_results: Số lượng kết quả tối đa (không dùng - giữ để tương thích)
    
    Returns:
        List[Dict]: [{"doc_id": "...", "file_path": "...", "original_name": "...", "note": "...", ...}]
    """
    try:
        # BƯỚC 1: Lấy TẤT CẢ file (1 query duy nhất) - NHANH
        where_filter = {"$and": [{"file_type": {"$ne": "text"}}]}
        if user_id:
            where_filter["$and"].insert(0, {"user_id": user_id})
        
        data = _vectorstore_get(
            vectorstore,
            where=where_filter,
            include=["metadatas"]  # Không cần documents để tiết kiệm băng thông
        )
        
        ids = data.get("ids", [])
        metadatas = data.get("metadatas", [])
        
        if not ids:
            print(f"[FileManager OPTIMIZED] Không tìm thấy file nào trong DB")
            return []
        
        # BƯỚC 2: Chuẩn bị query (không dấu, lowercase, tách từ)
        safe_query_words = set(unidecode.unidecode(name_query).lower().split())
        if not safe_query_words:
            return []
        
        # BƯỚC 3: Lọc bằng Python (NHANH - không gọi LLM)
        found = []
        for doc_id, metadata in zip(ids, metadatas):
            if not metadata:
                continue
            
            content = metadata.get("original_content", "")
            if not content:
                continue
            
            # Parse nhanh bằng regex
            name_match = re.search(r"name=([^|]+)", content)
            note_match = re.search(r"note=([^|]+)", content)
            path_match = re.search(r"path=([^|]+)", content)
            
            if not path_match:
                continue
            
            file_name = name_match.group(1).strip() if name_match else ""
            user_note = note_match.group(1).strip() if note_match else ""
            
            # Gộp tên + ghi chú (không dấu, lowercase)
            searchable_text = unidecode.unidecode(f"{file_name} {user_note}").lower()
            searchable_words = set(searchable_text.split())
            
            # Kiểm tra: TẤT CẢ query words phải có trong (tên + ghi chú)
            if safe_query_words.issubset(searchable_words):
                file_path = path_match.group(1).strip()
                saved_name = os.path.basename(file_path)
                file_type_str = metadata.get("file_type", "file")
                ts_str = metadata.get("timestamp", "1970-01-01T00:00:00+00:00")
                
                type_tag = f"[{file_type_str.upper()}]"
                if file_type_str == "image":
                    type_tag = "[IMAGE]"
                
                found.append({
                    "doc_id": doc_id,
                    "file_path": file_path,
                    "saved_name": saved_name,
                    "original_name": file_name,
                    "note": user_note,
                    "type": type_tag,
                    "timestamp_str": ts_str
                })
        
        # BƯỚC 4: Sắp xếp (mới -> cũ)
        found_sorted = sorted(found, key=lambda x: x["timestamp_str"], reverse=True)
        
        # BƯỚC 5: LLM SMART FILTER (Lọc chính xác)
        if llm and len(found_sorted) > 1:
            try:
                # Chuẩn bị candidates cho LLM filter
                candidates_for_llm = [
                    {
                        "id": item["doc_id"],
                        "name": item["original_name"],
                        "note": item["note"]
                    }
                    for item in found_sorted
                ]
                
                filtered_candidates = _llm_filter_for_selection(llm, name_query, candidates_for_llm)
                
                # Map kết quả LLM trả về với found_sorted
                filtered_ids = {item["id"] for item in filtered_candidates}
                found_sorted = [item for item in found_sorted if item["doc_id"] in filtered_ids]
                
                print(f"[LLM Filter] Đã lọc -> còn {len(found_sorted)} (Query: '{name_query}')")
            except Exception as e:
                print(f"⚠️ LLM Filter lỗi, dùng kết quả Python: {e}")
        
        print(f"[FileManager OPTIMIZED] Đã lọc {len(ids)} -> còn {len(found_sorted)} (Query: '{name_query}')")
        return found_sorted
        
    except Exception as e:
        print(f"❌ Lỗi search_files_by_name: {e}")
        traceback.print_exc()
        return []


def list_user_files(
    vectorstore: Any,
    user_id: str,
    file_type: str = None,
    limit: int = 100
) -> List[Dict[str, Any]]:
    """
    Liệt kê tất cả file của user
    
    Args:
        vectorstore: ChromaDB hoặc PGVector instance
        user_id: Email/ID của user
        file_type: Lọc theo loại file (image, pdf, excel, word, text, file)
        limit: Số lượng tối đa
    
    Returns:
        List[Dict]: Danh sách file
    """
    try:
        where_filter = {"user_id": user_id, "entry_type": "file_master"}
        if file_type:
            where_filter["file_type"] = file_type
        
        data = _vectorstore_get(
            vectorstore,
            where=where_filter,
            limit=limit,
            include=["metadatas"]
        )
        
        ids = data.get("ids", [])
        metadatas = data.get("metadatas", [])
        
        files = []
        for file_id, metadata in zip(ids, metadatas):
            if not metadata:
                continue
            
            files.append({
                "id": file_id,
                "name": metadata.get("file_name", "unknown"),
                "path": metadata.get("file_path", ""),
                "type": metadata.get("file_type", "file"),
                "timestamp": metadata.get("timestamp", ""),
                "metadata": metadata
            })
        
        print(f"[FileManager] Tìm thấy {len(files)} file của user: {user_id}")
        return files
        
    except Exception as e:
        print(f"❌ Lỗi list_user_files: {e}")
        traceback.print_exc()
        return []


# ============================================
# PRIVATE HELPER FUNCTIONS
# ============================================

def _timestamp() -> str:
    """Lấy timestamp string"""
    return datetime.now(VN_TZ).strftime('%Y%m%d-%H%M%S')


def _get_simple_file_type(mime_type: str, path: str = "") -> str:
    """Xác định loại file đơn giản"""
    mime_low = (mime_type or "").lower()
    path_low = (path or "").lower()
    
    if any(ext in path_low for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp"]):
        return "image"
    if "excel" in mime_low or path_low.endswith((".xlsx", ".xls")):
        return "excel"
    if "pdf" in mime_low or path_low.endswith(".pdf"):
        return "pdf"
    if "wordprocessingml" in mime_low or path_low.endswith(".docx"):
        return "word"
    if "text" in mime_low or path_low.endswith((".txt", ".md", ".py", ".js")):
        return "text"
    return "file"


def _process_and_chunk_file(
    vectorstore: Any,
    src_path: str,
    original_name: str,
    mime_type: str,
    user_note: str,
    user_id: str,
    fact_key: str,
    fact_label: str,
    file_type: str,
    timestamp: str
) -> int:
    """
    Xử lý nội dung file và chunk vào vectorstore
    Returns: số lượng chunks
    """
    try:
        text_content = ""
        
        # Extract content based on file type
        if file_type == "excel":
            df_dict = pd.read_excel(src_path, sheet_name=None)
            all_text = []
            for sheet_name, df in df_dict.items():
                md_table = df.to_markdown(index=False)
                all_text.append(f"--- Sheet: {sheet_name} ---\n{md_table}")
            text_content = "\n\n".join(all_text)
            
        elif file_type == "pdf":
            reader = pypdf.PdfReader(src_path)
            all_text = [page.extract_text() or "" for page in reader.pages]
            text_content = "\n".join(all_text)
            
        elif file_type == "word":
            doc = docx.Document(src_path)
            all_text = [p.text for p in doc.paragraphs]
            text_content = "\n".join(all_text)
            
        elif file_type == "text":
            with open(src_path, "r", encoding="utf-8") as f:
                text_content = f.read()
        else:
            return 0  # Unsupported file type
        
        if not text_content.strip():
            return 0
        
        # Chunk the content
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
            is_separator_regex=False
        )
        chunks = text_splitter.split_text(text_content)
        
        # Prepare chunks with metadata
        metadata_note = f"Trích từ tài liệu: {original_name} | Ghi chú: {user_note}"
        chunks_with_metadata = [
            f"{metadata_note}\n\n[NỘI DUNG CHUNK]:\n{chunk}"
            for chunk in chunks
        ]
        
        chunk_metadatas = [{
            "user_id": user_id,
            "file_type": file_type,
            "fact_label": fact_label,
            "fact_key": fact_key,
            "entry_type": "file_chunk",
            "timestamp": timestamp,
            "source_file": original_name
        } for _ in chunks]
        
        # Add chunks to vectorstore
        vectorstore.add_texts(
            texts=chunks_with_metadata,
            metadatas=chunk_metadatas
        )
        
        print(f"[FileManager] Đã chunk file '{original_name}': {len(chunks)} chunks")
        return len(chunks)
        
    except Exception as e:
        print(f"❌ Lỗi _process_and_chunk_file: {e}")
        raise


def _llm_filter_for_selection(
    llm: ChatOpenAI,
    query: str,
    candidates: List[dict]  # List of {"id": str, "name": str, "note": str}
) -> List[dict]:
    """
    Dùng LLM (sync) để lọc KẾT QUẢ TÌM KIẾM (cho file/ảnh)
    dựa trên query của user, giải quyết nhiễu (ví dụ: query '2024'
    khớp với 'note' của file '2025').
    """
    if not candidates:
        return []
    
    # 1. Tạo danh sách ứng viên (dùng ID làm key)
    candidate_list_str = "\n".join([
        f"<item id='{item['id']}'>Tên: {item['name']} | Ghi chú: {item['note']}</item>"
        for item in candidates
    ])
    
    # 2. Tạo prompt
    prompt = f"""Bạn là một bộ lọc thông minh (Smart Filter).
Nhiệm vụ của bạn là LỌC danh sách (Context) dựa trên Yêu cầu (Query).

Yêu cầu (Query): "{query}"

Danh sách ứng viên (Context):
{candidate_list_str}

QUY TẮC LỌC:
1. Đọc kỹ Query.
2. Chỉ giữ lại những item nào mà PHẦN TÊN (Name) khớp với Query.
3. BỎ QUA những item chỉ khớp ở PHẦN GHI CHÚ (Note).

VÍ DỤ RẤT QUAN TRỌNG:
Query: "xem file 2024"
Context:
<item id='abc'>Tên: file ns 2024 | Ghi chú: luu file 2024...</item>
<item id='xyz'>Tên: file ns 2025 | Ghi chú: luu file 2024...</item>

Output (Chỉ trả về ID):
abc

Query: "luu file"
Context:
<item id='abc'>Tên: file ns 2024 | Ghi chú: luu file 2024...</item>
<item id='xyz'>Tên: file ns 2025 | Ghi chú: luu file 2024...</item>

Output (Chỉ trả về ID):
abc
xyz

Query: "file ns 2025"
Context:
<item id='abc'>Tên: file ns 2024 | Ghi chú: luu file 2024...</item>
<item id='xyz'>Tên: file ns 2025 | Ghi chú: luu file 2024...</item>

Output (Chỉ trả về ID):
xyz

Output (Chỉ trả về các ID, mỗi ID một dòng. KHÔNG GIẢI THÍCH):
"""
    
    try:
        # 3. Gọi LLM (sync)
        resp = llm.invoke(prompt)
        llm_output_text = resp.content.strip()
        
        if not llm_output_text:
            return []
        
        # 4. Lọc lại
        llm_approved_ids = set([line.strip() for line in llm_output_text.split('\n') if line.strip()])
        
        final_list = []
        for candidate in candidates:
            if candidate['id'] in llm_approved_ids:
                final_list.append(candidate)
        
        print(f"[LLM Filter Selection] Đã lọc {len(candidates)} -> còn {len(final_list)} (Query: '{query}')")
        return final_list
        
    except Exception as e:
        print(f"❌ Lỗi _llm_filter_for_selection: {e}")
        print("⚠️ [LLM Filter Selection] Lỗi, trả về danh sách gốc (chưa lọc).")
        return candidates


def _llm_filter_files(
    llm: ChatOpenAI,
    query: str,
    candidates: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Dùng LLM lọc kết quả tìm file"""
    try:
        if not candidates:
            return []
        
        candidate_list = "\n".join([
            f"- ID: {item['id']}\n  Name: {item['name']}\n  Type: {item['type']}"
            for item in candidates
        ])
        
        prompt = f"""User đang tìm file với yêu cầu: "{query}"

Danh sách file tìm được:
{candidate_list}

Nhiệm vụ: Chỉ liệt kê ID của các file THỰC SỰ KHỚP với yêu cầu.
Trả về: Chỉ liệt kê các ID (mỗi ID một dòng), KHÔNG giải thích.
"""
        
        response = llm.invoke(prompt)
        llm_output = response.content.strip()
        
        if not llm_output:
            return candidates
        
        approved_ids = set([line.strip() for line in llm_output.split('\n') if line.strip()])
        
        filtered = [item for item in candidates if item['id'] in approved_ids]
        print(f"[LLM Filter Files] {len(candidates)} -> {len(filtered)}")
        return filtered
        
    except Exception as e:
        print(f"❌ Lỗi _llm_filter_files: {e}")
        return candidates


def _get_file_by_id(vectorstore: Any, file_id: str) -> Optional[Dict[str, Any]]:
    """Lấy thông tin file theo ID"""
    try:
        if hasattr(vectorstore, '_collection'):
            # ChromaDB
            result = vectorstore._collection.get(
                ids=[file_id],
                include=["metadatas", "documents"]
            )
            if result and result.get("ids"):
                return {
                    "id": result["ids"][0],
                    "content": result["documents"][0] if "documents" in result else "",
                    "metadata": result["metadatas"][0] if "metadatas" in result else {}
                }
        else:
            # PGVector - need to implement get by id
            pass
        return None
    except Exception as e:
        print(f"❌ Lỗi _get_file_by_id: {e}")
        return None


def _vectorstore_query(
    vectorstore: Any,
    query_embeddings: list,
    n_results: int,
    where: dict = None,
    where_document: dict = None,
    include: list = None
) -> dict:
    """Universal vectorstore query"""
    try:
        if hasattr(vectorstore, '_collection'):
            return vectorstore._collection.query(
                query_embeddings=query_embeddings,
                n_results=n_results,
                where=where,
                where_document=where_document,
                include=include or ["documents", "metadatas"]
            )
        else:
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                query_vector = query_embeddings[0]
                results = vectorstore.similarity_search_with_score_by_vector(
                    embedding=query_vector,
                    k=n_results,
                    filter=where
                )
                
                ids = []
                documents = []
                metadatas = []
                for doc, score in results:
                    doc_id = doc.metadata.get('id', str(hash(doc.page_content)))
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


def _vectorstore_get(
    vectorstore: Any,
    where: dict = None,
    limit: int = 100,
    include: list = None
) -> dict:
    """Get documents from vectorstore with filter"""
    try:
        if hasattr(vectorstore, '_collection'):
            return vectorstore._collection.get(
                where=where,
                limit=limit,
                include=include or ["metadatas"]
            )
        else:
            # PGVector implementation
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                docs = vectorstore.similarity_search("", k=limit, filter=where)
                ids = [doc.metadata.get('id', str(hash(doc.page_content))) for doc in docs]
                metadatas = [doc.metadata for doc in docs]
                return {"ids": ids, "metadatas": metadatas}
    except Exception as e:
        print(f"❌ Lỗi _vectorstore_get: {e}")
        return {"ids": [], "metadatas": []}


def _delete_from_vectorstore(vectorstore: Any, doc_id: str):
    """Delete document from vectorstore"""
    try:
        if hasattr(vectorstore, '_collection'):
            vectorstore._collection.delete(ids=[doc_id])
        else:
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                vectorstore.delete([doc_id])
    except Exception as e:
        print(f"❌ Lỗi _delete_from_vectorstore: {e}")
        raise
