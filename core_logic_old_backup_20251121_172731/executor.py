# core_logic/executor.py
"""
ToolExecutor - Business logic execution layer.

This module contains the ToolExecutor class which handles the execution
of all business logic for tools. Each method corresponds to one tool
and contains the FULL logic from app.py, independent of any UI framework.

Each method returns structured data (dict) instead of UI objects,
making it reusable across Chainlit UI, Flask API, CLI, etc.
"""

import os
import asyncio
import uuid
import re
import unidecode
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple
from collections import defaultdict

import pytz

# Import dependencies (ensure these are available)
try:
    import task_manager as tm
except ImportError:
    tm = None

try:
    import note_manager
except ImportError:
    note_manager = None

try:
    import file_manager
except ImportError:
    file_manager = None

# Import from core_logic package
from .context import UserContext
from .helpers import (
    load_user_fact_dict,
    save_user_fact_dict,
    call_llm_to_classify,
    get_text_splitter,
    timestamp as _timestamp,
    parse_when_to_dt,
)

VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")


class ToolExecutor:
    """
    Execute business logic cho từng tool.
    FULL logic từ app.py, không phụ thuộc Chainlit.
    
    Mỗi method trả về structured data thay vì gọi cl.Message().
    """
    
    def __init__(self, context: UserContext):
        """
        Initialize ToolExecutor với UserContext.
        
        Args:
            context: UserContext object chứa tất cả dependencies
        """
        self.ctx = context
    
    # ========================================================================
    # HELPER METHODS (from app.py)
    # ========================================================================
    
    def _build_rag_filter_from_query(self, query: str) -> Optional[dict]:
        """
        (SỬA LỖI V89 + FILE TYPE DETECTION + V103: TẤT CẢ FILE/ẢNH)
        Phát hiện loại file từ câu query và build filter cho ChromaDB.
        
        Copy từ app.py _build_rag_filter_from_query
        """
        q_low = unidecode.unidecode(query.lower())
        
        # V103: Phát hiện yêu cầu lấy TẤT CẢ
        is_all_request = bool(re.search(r'\b(tat ca|tất cả|all|ds|danh sach)\b', q_low))
        has_in_category = bool(re.search(r'\b(trong|vao|o|tai|of|in)\b', q_low))
        
        has_both_file_and_image = (
            bool(re.search(r'\b(file|tai lieu|tài liệu)\b', q_low)) and 
            bool(re.search(r'\b(anh|hinh|image)\b', q_low))
        )
        
        # V108: Nếu có "ds/xem/tất cả" + "trong" → KHÔNG filter entry_type
        if is_all_request and has_in_category:
            print(f"[_build_rag_filter] (V108) Phát hiện 'ds/xem TRONG danh mục' → KHÔNG lọc entry_type.")
            return None
        
        # V112: CHỈ lọc file_master khi có từ khóa FILE/ẢNH rõ ràng
        # KHÔNG tự động lọc file khi chỉ có "danh sách" (có thể là danh sách IP, password,...)
        has_file_keywords = bool(re.search(r'\b(file|tai lieu|tài liệu|anh|hinh|image|document)\b', q_low))
        
        if has_both_file_and_image:
            print(f"[_build_rag_filter] (V112) Phát hiện FILE + ẢNH → Lọc entry_type=file_master.")
            return {"entry_type": "file_master"}
        
        # Nếu có "tất cả/ds" + có từ khóa FILE/ẢNH → Lọc file_master
        if is_all_request and has_file_keywords:
            print(f"[_build_rag_filter] (V112) Phát hiện 'TẤT CẢ' + FILE/ẢNH → Lọc entry_type=file_master.")
            return {"entry_type": "file_master"}
        
        # Kiểm tra loại file CỤ THỂ
        has_list_context = bool(re.search(r'\b(ds|danh sach|xem|tat ca|tất cả|list|liet ke|liệt kê)\b', q_low))
        
        if has_list_context:
            if re.search(r'\b(word|docx?|van ban|văn bản)\b', q_low):
                print(f"[_build_rag_filter] Phát hiện lọc file WORD.")
                return {
                    "$and": [
                        {"file_type": "word"},
                        {"entry_type": "file_master"}
                    ]
                }
            
            if re.search(r'\b(excel|xlsx?|xls|trang tinh|trang tính)\b', q_low):
                print(f"[_build_rag_filter] Phát hiện lọc file EXCEL.")
                return {
                    "$and": [
                        {"file_type": "excel"},
                        {"entry_type": "file_master"}
                    ]
                }
            
            if re.search(r'\bpdf\b', q_low):
                print(f"[_build_rag_filter] Phát hiện lọc file PDF.")
                return {
                    "$and": [
                        {"file_type": "pdf"},
                        {"entry_type": "file_master"}
                    ]
                }
        
        # Tìm ảnh
        if re.search(r"\b(anh|hinh|images?|imgs?)\b", q_low):
            print(f"[_build_rag_filter] (V89) Phát hiện lọc (chỉ) ảnh GỐC.")
            return {
                "$and": [
                    {"file_type": "image"},
                    {"entry_type": "file_master"}
                ]
            }

        # Tìm file chung chung
        file_keywords = ["file", "tai lieu", "tài liệu", "document"]
        if any(re.search(r"\b" + re.escape(kw) + r"\b", q_low) for kw in file_keywords):
            print(f"[_build_rag_filter] (V89) Phát hiện lọc file GỐC (master).")
            return {"entry_type": "file_master"}
        
        return None
    
    def _helper_sort_results_by_timestamp(
        self,
        ids: List[str], 
        docs: List[str], 
        metadatas: List[dict]
    ) -> List[Tuple[str, str, dict]]:
        """
        (V94) Sắp xếp kết quả Chroma theo 'timestamp' (mới nhất lên đầu).
        
        Copy từ app.py _helper_sort_results_by_timestamp
        """
        temp_results_list = []
        
        for doc_id, content, metadata in zip(ids, docs, metadatas):
            ts_str = "1970-01-01T00:00:00+00:00"  # Fallback
            
            if metadata and metadata.get("timestamp"):
                ts_str = metadata.get("timestamp")
            
            temp_results_list.append({
                "id": doc_id, 
                "content": content, 
                "metadata": metadata, 
                "timestamp_str": ts_str
            })
        
        try:
            sorted_temp_list = sorted(
                temp_results_list, 
                key=lambda x: x["timestamp_str"], 
                reverse=True
            )
        except Exception as e_sort:
            print(f"⚠️ Lỗi khi sắp xếp timestamp (V94): {e_sort}. Dùng danh sách gốc.")
            sorted_temp_list = temp_results_list

        return [
            (item["id"], item["content"], item["metadata"]) 
            for item in sorted_temp_list
        ]
    
    def _vectorstore_query(self, vectorstore: Any, query_embeddings: list, n_results: int, 
                          where: dict = None, where_document: dict = None, include: list = None):
        """
        Universal vectorstore query wrapper - works with both ChromaDB and PGVector.
        
        Copy từ app.py _vectorstore_query
        """
        try:
            if hasattr(vectorstore, '_collection'):
                # ChromaDB
                return vectorstore._collection.query(
                    query_embeddings=query_embeddings,
                    n_results=n_results,
                    where=where,
                    where_document=where_document,
                    include=include or ["documents", "metadatas", "ids"]
                )
            else:
                # PGVector
                from langchain_postgres.vectorstores import PGVector
                if isinstance(vectorstore, PGVector):
                    query_vector = query_embeddings[0] if isinstance(query_embeddings, list) else query_embeddings
                    
                    results_with_scores = vectorstore.similarity_search_with_score_by_vector(
                        embedding=query_vector,
                        k=n_results,
                        filter=where
                    )
                    
                    ids = []
                    documents = []
                    metadatas = []
                    
                    for doc, score in results_with_scores:
                        doc_id = doc.metadata.get('id', doc.metadata.get('chroma_id', str(hash(doc.page_content))))
                        ids.append(doc_id)
                        documents.append(doc.page_content)
                        metadatas.append(doc.metadata)
                    
                    return {
                        "ids": [ids],
                        "documents": [documents],
                        "metadatas": [metadatas]
                    }
                else:
                    raise ValueError(f"Unsupported vectorstore type: {type(vectorstore)}")
        except Exception as e:
            print(f"❌ [VectorStore Query] Error: {e}")
            raise
    
    def _vectorstore_get(self, vectorstore: Any, where: dict = None, 
                        where_document: dict = None, include: list = None, ids: list = None):
        """
        Universal vectorstore get wrapper - works with both ChromaDB and PGVector.
        
        Copy từ app.py _vectorstore_get
        """
        try:
            if hasattr(vectorstore, '_collection'):
                # ChromaDB
                return vectorstore._collection.get(
                    where=where,
                    where_document=where_document,
                    include=include or ["documents", "metadatas"],
                    ids=ids
                )
            else:
                # PGVector
                from langchain_postgres.vectorstores import PGVector
                if isinstance(vectorstore, PGVector):
                    if ids:
                        docs = vectorstore.similarity_search("", k=10000, filter={"id": {"$in": ids}} if where else where)
                    else:
                        docs = vectorstore.similarity_search("", k=10000, filter=where)
                    
                    result_ids = []
                    result_docs = []
                    result_metas = []
                    
                    for doc in docs:
                        doc_id = (doc.metadata.get("id") or 
                                 doc.metadata.get("chroma_id") or 
                                 doc.metadata.get("uuid") or
                                 doc.metadata.get("doc_id") or
                                 getattr(doc, 'id', ""))
                        
                        result_ids.append(doc_id)
                        result_docs.append(doc.page_content)
                        result_metas.append(doc.metadata)
                    
                    return {
                        "ids": result_ids,
                        "documents": result_docs,
                        "metadatas": result_metas
                    }
                else:
                    raise ValueError(f"Unsupported vectorstore type: {type(vectorstore)}")
        except Exception as e:
            print(f"❌ [VectorStore Get] Error: {e}")
            raise
    
    # ========================================================================
    # TOOL: HOI_THONG_TIN - FULL LOGIC from app.py (V96-V111)
    # ========================================================================
    
    async def execute_hoi_thong_tin(self, cau_hoi: str) -> dict:
        """
        📚 HỎI THÔNG TIN - TÌM KIẾM theo NỘI DUNG/CHỦ ĐỀ/DANH MỤC (RAG).
        
        ✅ DÙNG KHI user muốn:
        - Tìm theo CHỦ ĐỀ: "hình về du lịch", "ảnh thuộc danh mục du lịch", "file trong du lịch"
        - Hỏi về NỘI DUNG: "tôi thích ăn gì?", "thông tin sản phẩm X"
        - Xem DANH MỤC: "cho tôi danh mục"
        
        ❌ KHÔNG DÙNG khi user muốn tìm file có TÊN CỤ THỂ (dùng tim_kiem_file).
        
        FULL LOGIC from app.py lines 7255-8500 (~1245 lines)
        - V95: Ưu tiên lệnh 'danh mục'
        - V96: Dùng câu hỏi gốc cho vector search
        - V99: Fast path for Q&A
        - V103: Phát hiện "trong [danh mục]"
        - V104: Performance logging
        - V105: Tăng n_results khi có fact_key
        - V111: Parallel GPT classify + Embeddings
        
        Returns:
            {
                "type": "text" | "grid" | "category_list",
                "content": "...",
                "success": True/False,
                "data": {...}  # Structured data for UI rendering
            }
        """
        # --- 🚀 PERFORMANCE LOGGING (V104) 🚀 ---
        import time
        perf_start = time.time()
        perf_times = {}
        
        try:
            # --- Lấy các dependencies ---
            llm = self.ctx.llm_logic
            vectorstore = self.ctx.vectorstore
            user_id_str = self.ctx.user_id_str
            user_email = self.ctx.user_email
            embeddings = self.ctx.embeddings
            
            if not all([llm, vectorstore, user_id_str]):
                return {
                    "type": "text",
                    "content": "❌ Lỗi: Thiếu (llm, vectorstore, user_id_str).",
                    "success": False
                }

            print(f"[execute_hoi_thong_tin] Đang RAG (Sửa lỗi V96) với query: '{cau_hoi}'")
            
            # --- 🚀 BẮT ĐẦU SỬA LỖI V95 (ƯU TIÊN LỆNH 'DANH MỤC') 🚀 ---
            try:
                q_low_norm = unidecode.unidecode(cau_hoi.lower())
                
                # Kiểm tra lệnh xem danh mục - CHỈ khi KHÔNG có từ khóa cụ thể khác
                has_danh_muc = "danh muc" in q_low_norm
                has_specific_keywords = any(kw in q_low_norm for kw in ["hinh", "anh", "file", "video", "du lich", "san pham", "thong tin"])
                is_category_query = has_danh_muc and not has_specific_keywords
                
                if is_category_query:
                    print(f"[execute_hoi_thong_tin] (Sửa lỗi V95) PHÁT HIỆN LỆNH ƯU TIÊN: '{cau_hoi}'. Đang chạy logic 'show_category_items'...")
                    
                    fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
                    
                    if not fact_dict:
                        return {
                            "type": "category_list",
                            "content": "ℹ️ Bạn chưa lưu danh mục nào (Từ điển fact đang trống).",
                            "success": True,
                            "data": {"categories": []}
                        }
                    
                    labels_to_keys = {}
                    for d in fact_dict.values():
                        if isinstance(d, dict) and d.get('label') and d.get('key') != 'danh_muc':
                            labels_to_keys[d.get('label')] = d.get('key')
                        elif isinstance(d, str) and d != 'danh_muc' and d != 'general':
                            label = d.replace("_", " ").title()
                            labels_to_keys[label] = d
                    
                    if not labels_to_keys:
                        return {
                            "type": "category_list",
                            "content": "ℹ️ Bạn chưa lưu danh mục nào (Từ điển fact đang trống).",
                            "success": True,
                            "data": {"categories": []}
                        }
                    
                    categories = [
                        {"label": label, "key": key}
                        for label, key in sorted(labels_to_keys.items())
                    ]
                    
                    return {
                        "type": "category_list",
                        "content": "✅ **Các danh mục (Label) hiện tại của bạn:**\n(Bấm để xem chi tiết)",
                        "success": True,
                        "data": {
                            "categories": categories
                        }
                    }
                    
            except Exception as e_prio:
                print(f"⚠️ Lỗi khi check ưu tiên 'danh muc' (V95): {e_prio}. Tiếp tục RAG...")
            # --- 🚀 KẾT THÚC SỬA LỖI V95 🚀 ---

            # --- 🚀 BƯỚC 1: TÌM BỘ LỌC METADATA (file_type) 🚀 ---
            file_type_filter = self._build_rag_filter_from_query(cau_hoi)
            
            # --- 🚀 BƯỚC 2: OPTIMIZATION - FAST PATH (V99) 🚀 ---
            q_low = cau_hoi.lower()
            has_list_keywords = bool(re.search(r'\b(tat ca|tất cả|toan bo|toàn bộ|danh sach|danh sách|list|ds)\b', q_low))
            
            is_simple_qa = (
                not file_type_filter
                and "danh muc" not in q_low
                and not has_list_keywords
            )
            
            if is_simple_qa:
                # FAST PATH: SKIP phân loại, đi thẳng vector search
                print(f"[execute_hoi_thong_tin] (V99) ⚡ FAST PATH: Q&A đơn giản, SKIP call_llm_to_classify")
                perf_times['classify'] = 0
                target_fact_key = "general"
                target_fact_label = "General"
                core_search_query = cau_hoi
                is_general_query = False
            else:
                # SLOW PATH: Gọi LLM phân loại đầy đủ
                print(f"[execute_hoi_thong_tin] (V99) 🐌 SLOW PATH: Câu hỏi phức tạp, gọi call_llm_to_classify")
                fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
                
                # --- 🚀 V111: PARALLEL OPTIMIZATION - Chạy song song GPT classify + Embeddings 🚀 ---
                print(f"[execute_hoi_thong_tin] (V111) ⚡ Chạy SONG SONG: GPT classify + Embeddings")
                classify_start = time.time()
                
                classify_task = call_llm_to_classify(llm, cau_hoi, fact_dict)
                embed_task = asyncio.to_thread(embeddings.embed_query, cau_hoi)
                
                (target_fact_key, target_fact_label, core_search_query), query_vector_early = await asyncio.gather(
                    classify_task, embed_task
                )
                
                perf_times['classify'] = time.time() - classify_start
                print(f"[execute_hoi_thong_tin] (V111) ✅ Song song hoàn tất: classify={perf_times['classify']:.3f}s")
                # --- 🚀 KẾT THÚC V111 🚀 ---
                
                is_general_query = (core_search_query.upper() == "ALL" or not core_search_query.strip())
            
            # --- 🚀 BƯỚC 3: XỬ LÝ "DANH MUC" (FAST PATH bỏ qua) 🚀 ---
            if not is_simple_qa and target_fact_key == "danh_muc":
                print(f"[execute_hoi_thong_tin] Xử lý đặc biệt cho 'danh_muc' (Fallback V61).")
                fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
                if not fact_dict:
                    return {
                        "type": "category_list",
                        "content": "ℹ️ Bạn chưa lưu danh mục nào.",
                        "success": True,
                        "data": {"categories": []}
                    }
                
                labels_to_keys = {}
                for d in fact_dict.values():
                    if isinstance(d, dict) and d.get('label') and d.get('key') != 'danh_muc':
                        labels_to_keys[d.get('label')] = d.get('key')
                    elif isinstance(d, str) and d != 'danh_muc' and d != 'general':
                        label = d.replace("_", " ").title()
                        labels_to_keys[label] = d
                
                if not labels_to_keys:
                    return {
                        "type": "category_list",
                        "content": "ℹ️ Bạn chưa lưu danh mục nào.",
                        "success": True,
                        "data": {"categories": []}
                    }
                
                categories = [
                    {"label": label, "key": key}
                    for label, key in sorted(labels_to_keys.items())
                ]
                
                return {
                    "type": "category_list",
                    "content": "✅ **Các danh mục (Label) hiện tại của bạn:**",
                    "success": True,
                    "data": {"categories": categories}
                }
            
            # --- 🚀 BƯỚC 4: XÂY DỰNG BỘ LỌC 🚀 ---
            where_clause = {}
            final_filter_list = [{"user_id": user_email}]
            
            is_general_query = (core_search_query.upper() == "ALL" or not core_search_query.strip())
            
            if is_general_query:
                # GENERAL: Lọc theo fact_key
                print("[execute_hoi_thong_tin] B4: Lọc CHUNG (General)")
                if file_type_filter:
                    final_filter_list.append(file_type_filter)
                if target_fact_key and target_fact_key != 'general':
                    final_filter_list.append({'fact_key': target_fact_key})
                    if target_fact_label and target_fact_label.lower() != 'general':
                        final_filter_list.append({'fact_label': target_fact_label})
            else:
                # SPECIFIC
                print("[execute_hoi_thong_tin] B4: Lọc CỤ THỂ (Specific)")
                if file_type_filter:
                    final_filter_list.append(file_type_filter)
                
                # V103: Phát hiện "trong [danh mục]"
                q_low_norm = unidecode.unidecode(cau_hoi.lower())
                has_in_category = bool(re.search(r'\b(trong|vao|o|tai|of|in)\b', q_low_norm))
                
                if has_in_category and target_fact_key and target_fact_key != 'general':
                    print(f"[execute_hoi_thong_tin] B4 (V103): Phát hiện 'TRONG danh mục' → Thêm fact_key: {target_fact_key}")
                    final_filter_list.append({'fact_key': target_fact_key})
            
            print(f"[execute_hoi_thong_tin] B4: Bộ lọc cuối cùng: {final_filter_list}")
            
            if len(final_filter_list) > 1:
                where_clause = {"$and": final_filter_list}
            elif len(final_filter_list) == 1:
                where_clause = final_filter_list[0]
            else:
                where_clause = None
            
            final_where_for_chroma = where_clause if where_clause else None

            # --- 🚀 BƯỚC 5: THỰC THI 🚀 ---
            if is_general_query:
                # GENERAL: Return list of items
                print(f"[execute_hoi_thong_tin] B5a (GENERAL): Trả về danh sách items")
                if not target_fact_label:
                    target_fact_label = target_fact_key.replace("_", " ").title()
                
                # Get all matching items
                try:
                    results = await asyncio.to_thread(
                        self._vectorstore_get,
                        vectorstore,
                        where=final_where_for_chroma,
                        include=["documents", "metadatas"]  # Lấy cả documents và metadatas
                    )
                    
                    items = []
                    seen_parent_ids = set()
                    
                    if results:
                        ids = results.get("ids", [])
                        docs = results.get("documents", [])
                        metas = results.get("metadatas", [])
                        
                        # Pass 1: Lấy tất cả parent_doc và file_master
                        for idx, (doc_id, doc_text, meta) in enumerate(zip(ids, docs, metas)):
                            if not meta:
                                continue
                            
                            entry_type = meta.get("entry_type", "")
                            
                            # CHỈ lấy parent_doc hoặc file_master
                            if entry_type == "parent_doc":
                                parent_id = meta.get("parent_id", "")
                                if parent_id and parent_id in seen_parent_ids:
                                    continue  # Bỏ qua duplicate parent
                                
                                if parent_id:
                                    seen_parent_ids.add(parent_id)
                                
                                content = meta.get("full_content", "") or doc_text or ""
                                
                                items.append({
                                    "id": doc_id,
                                    "content": content,
                                    "fact_key": meta.get("fact_key", ""),
                                    "fact_label": meta.get("fact_label", ""),
                                    "file_type": meta.get("file_type", "text"),
                                    "timestamp": meta.get("timestamp", ""),
                                    "entry_type": entry_type
                                })
                            
                            elif entry_type == "file_master":
                                content = meta.get("original_content", "") or doc_text or ""
                                
                                items.append({
                                    "id": doc_id,
                                    "content": content,
                                    "fact_key": meta.get("fact_key", ""),
                                    "fact_label": meta.get("fact_label", ""),
                                    "file_type": meta.get("file_type", "file"),
                                    "timestamp": meta.get("timestamp", ""),
                                    "entry_type": entry_type
                                })
                    
                    # Format response text với danh sách chi tiết
                    if not items:
                        return {
                            "type": "text",
                            "content": f"ℹ️ Không tìm thấy mục nào trong '{target_fact_label}'.",
                            "success": True
                        }
                    
                    # Build text response với danh sách
                    response_text = f"✅ **Tìm thấy {len(items)} mục trong '{target_fact_label}':**\n\n"
                    
                    for idx, item in enumerate(items[:50], 1):  # Limit 50 items
                        content = item.get("content", "")
                        if len(content) > 200:
                            content = content[:200] + "..."
                        
                        timestamp = item.get("timestamp", "")
                        if timestamp:
                            try:
                                from datetime import datetime
                                dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                                time_str = dt.strftime("%d/%m/%Y %H:%M")
                            except:
                                time_str = timestamp[:16]
                        else:
                            time_str = ""
                        
                        response_text += f"{idx}. {content}\n"
                        if time_str:
                            response_text += f"   📅 {time_str}\n"
                        response_text += "\n"
                    
                    return {
                        "type": "text",
                        "content": response_text,
                        "success": True
                    }
                except Exception as e_general:
                    print(f"[execute_hoi_thong_tin] Lỗi GENERAL: {e_general}")
                    return {
                        "type": "text",
                        "content": f"❌ Lỗi khi lấy danh sách: {e_general}",
                        "success": False
                    }
            else:
                # SPECIFIC: Vector search
                search_vector_query = cau_hoi
                print(f"[execute_hoi_thong_tin] B5b (SPECIFIC / V96): Tìm vector với câu hỏi gốc: '{search_vector_query}'")
                
                # V111: Sử dụng embedding đã tính sẵn
                if 'query_vector_early' in locals():
                    print(f"[execute_hoi_thong_tin] (V111) ⚡ Sử dụng embedding đã tính sẵn")
                    query_vector = query_vector_early
                    perf_times['embeddings'] = 0
                else:
                    embed_start = time.time()
                    query_vector = await asyncio.to_thread(embeddings.embed_query, search_vector_query)
                    perf_times['embeddings'] = time.time() - embed_start
                
                # V105: Tăng n_results khi có fact_key filter
                def has_fact_key_in_filter(where_clause):
                    if not where_clause:
                        return False
                    if isinstance(where_clause, dict):
                        if 'fact_key' in where_clause:
                            return True
                        if '$and' in where_clause:
                            return any(has_fact_key_in_filter(f) for f in where_clause['$and'])
                        if '$or' in where_clause:
                            return any(has_fact_key_in_filter(f) for f in where_clause['$or'])
                    elif isinstance(where_clause, list):
                        return any(has_fact_key_in_filter(f) for f in where_clause)
                    return False
                
                has_fact_key_filter = has_fact_key_in_filter(final_where_for_chroma)
                n_results = 100 if has_fact_key_filter else 20
                print(f"[execute_hoi_thong_tin] B5c (V105): n_results={n_results} (fact_key_filter={has_fact_key_filter})")
                
                chroma_start = time.time()
                results = await asyncio.to_thread(
                    self._vectorstore_query,
                    vectorstore,
                    query_embeddings=[query_vector],
                    n_results=n_results,
                    where=final_where_for_chroma,
                    where_document=None,
                    include=["documents", "metadatas"]
                )
                perf_times['chroma'] = time.time() - chroma_start
                
                docs_goc_content = results.get("documents", [[]])[0]
                docs_goc_metadatas = results.get("metadatas", [[]])[0]
                ids_goc = results.get("ids", [[]])[0]
                
                # --- 🚀 SENTENCE WINDOW RETRIEVAL 🚀 ---
                sentence_window_start = time.time()
                final_docs = []
                final_metas = []
                seen_parents = set()
                
                for doc, meta in zip(docs_goc_content, docs_goc_metadatas):
                    entry_type = meta.get("entry_type", "")
                    
                    if entry_type == "search_chunk":
                        parent_id = meta.get("parent_id")
                        if parent_id and parent_id not in seen_parents:
                            parent_result = await asyncio.to_thread(
                                self._vectorstore_get,
                                vectorstore,
                                where={"parent_id": parent_id},
                                include=["metadatas"]
                            )
                            
                            if parent_result and parent_result.get("metadatas"):
                                for p_meta in parent_result["metadatas"]:
                                    if p_meta.get("entry_type") == "parent_doc":
                                        parent_content = p_meta.get("full_content", doc)
                                        final_docs.append(parent_content)
                                        final_metas.append(p_meta)
                                        seen_parents.add(parent_id)
                                        print(f"[SENTENCE WINDOW] Retrieved parent: {parent_id[:30]}...")
                                        break
                                else:
                                    final_docs.append(doc)
                                    final_metas.append(meta)
                            else:
                                final_docs.append(doc)
                                final_metas.append(meta)
                        else:
                            if parent_id not in seen_parents:
                                final_docs.append(doc)
                                final_metas.append(meta)
                    else:
                        final_docs.append(doc)
                        final_metas.append(meta)
                
                docs_goc_content = final_docs
                docs_goc_metadatas = final_metas
                perf_times['sentence_window'] = time.time() - sentence_window_start
                
                if not docs_goc_content:
                    # Tạo message hướng dẫn rõ ràng hơn
                    suggestion = "Bạn có thể thử:"
                    if "ip" in search_vector_query.lower():
                        suggestion += "\n• Nhập chính xác IP (VD: 10.1.2.15)\n• Hoặc hỏi: 'danh sách IP công ty'"
                    elif "pass" in search_vector_query.lower() or "password" in search_vector_query.lower():
                        suggestion += "\n• Nhập tên server cụ thể\n• Hoặc hỏi: 'danh sách password server'"
                    else:
                        suggestion += "\n• Nhập từ khóa rõ ràng hơn\n• Hoặc hỏi: 'xem tất cả [chủ đề]'"
                    
                    return {
                        "type": "text",
                        "content": f"ℹ️ Không tìm thấy thông tin về '{search_vector_query}'.\n\n{suggestion}",
                        "success": True
                    }
                
                # --- SORTING ---
                sort_start = time.time()
                final_results_to_display = self._helper_sort_results_by_timestamp(
                    ids_goc, docs_goc_content, docs_goc_metadatas
                )
                perf_times['sorting'] = time.time() - sort_start
                print(f"[execute_hoi_thong_tin] Đã sắp xếp {len(final_results_to_display)} kết quả")
                
                # --- B6. PHÂN LOẠI HIỂN THỊ ---
                has_text_in_final_results = False
                for _, content, metadata in final_results_to_display:
                    file_type = "text"
                    if metadata:
                        file_type = metadata.get("file_type", "text")
                    if file_type == "text":
                        has_text_in_final_results = True
                        break
                
                has_files_or_images = any(
                    meta and meta.get("file_type") != "text"
                    for _, _, meta in final_results_to_display
                )
                
                if (bool(file_type_filter) or has_files_or_images) and not has_text_in_final_results:
                    # DISPLAY FILES/IMAGES
                    print(f"[execute_hoi_thong_tin] B7: Hiển thị files/images")
                    
                    items = []
                    for doc_id, _, metadata in final_results_to_display:
                        if not metadata:
                            continue
                        file_type = metadata.get("file_type", "text")
                        if file_type == "text":
                            continue
                        
                        content = metadata.get("original_content", "")
                        name_match = re.search(r"name=([^|]+)", content)
                        note_match = re.search(r"note=([^|]+)", content)
                        path_match = re.search(r"path=([^|]+)", content)
                        
                        if name_match and path_match:
                            items.append({
                                "id": doc_id,
                                "name": name_match.group(1).strip(),
                                "note": note_match.group(1).strip() if note_match else "",
                                "file_type": file_type,
                                "path": path_match.group(1).strip(),
                                "fact_key": metadata.get("fact_key", ""),
                                "fact_label": metadata.get("fact_label", "")
                            })
                    
                    return {
                        "type": "file_grid",
                        "content": f"✅ Tìm thấy {len(items)} file/ảnh",
                        "success": True,
                        "data": {
                            "items": items,
                            "count": len(items)
                        }
                    }
                else:
                    # TEXT Q&A
                    print(f"[execute_hoi_thong_tin] B7: RAG Q&A với {len(final_results_to_display)} context")
                    
                    final_context_list = [content for _, content, _ in final_results_to_display if content]
                    context_tho = "\n---\n".join(final_context_list)
                    
                    # DEBUG: Print context
                    print(f"\n{'='*60}")
                    print(f"[DEBUG] CONTEXT GỬI CHO LLM:")
                    print(f"{'='*60}")
                    print(context_tho[:500])
                    print(f"{'='*60}\n")
                    
                    if not context_tho.strip():
                        return {
                            "type": "text",
                            "content": "ℹ️ Đã lọc, nhưng nội dung rỗng.",
                            "success": True
                        }
                    
                    llm_answer_start = time.time()
                    
                    custom_prompt = f"""
Bạn là một trợ lý thông tin CỰC KỲ THÔNG MINH. Nhiệm vụ của bạn là trả lời câu hỏi của người dùng (Input) dựa trên (Context).

Context:
{context_tho}

Input: {cau_hoi}

QUY TẮC PHÂN TÍCH (RẤT QUAN TRỌNG):
1. Context đã được SẮP XẾP THEO THỜI GIAN. Thông tin MỚI NHẤT nằm ở TRÊN CÙNG (Đầu tiên).
2. Nếu Context chứa thông tin MÂU THUẪN, hãy ƯU TIÊN TUYỆT ĐỐI thông tin đầu tiên (mới nhất).
3. Chỉ trả lời dựa trên thông tin MỚI NHẤT (Đầu tiên) nếu có mâu thuẫn.
4. Nếu context không có thông tin, hãy nói "Tôi không tìm thấy thông tin này trong context."

5. ⚠️ ĐẶC BIỆT QUAN TRỌNG - KHI CÓ IP/HOSTNAME/ID CỤ THỂ:
   - Nếu Input hỏi về "10.1.2.15" → CHỈ trả lời thông tin ĐÚNG về 10.1.2.15
   - KHÔNG lấy nhầm thông tin của 10.1.2.200 hay IP khác
   - Nếu Context có NHIỀU IP cùng lúc → TÌM phần liên quan CHÍNH XÁC với IP trong Input
   - Nếu Context KHÔNG CÓ thông tin cụ thể về IP đó → Nói "Không tìm thấy thông tin về [IP] trong context"

Ví dụ Context (Đã sắp xếp):
tôi CHỈ thích ăn phở
---
tôi thích ăn bún bò
---
tôi thích ăn cơm

Input: tôi thích ăn gì?
Câu trả lời (ĐÚNG): Bạn CHỈ thích ăn phở.

Input: {cau_hoi}
Câu trả lời (dựa trên thông tin MỚI NHẤT và CHÍNH XÁC với Input):
"""
                    
                    resp = await llm.ainvoke(custom_prompt)
                    perf_times['llm_answer'] = time.time() - llm_answer_start
                    llm_answer = resp.content.strip()
                    
                    if not llm_answer or "không có thông tin" in llm_answer.lower() or "không tìm thấy" in llm_answer.lower():
                        # Trả về câu trả lời của GPT (có thể có gợi ý) thay vì message cứng
                        if llm_answer and llm_answer.strip():
                            return {
                                "type": "text",
                                "content": llm_answer,
                                "success": True
                            }
                        else:
                            return {
                                "type": "text",
                                "content": f"ℹ️ Tôi tìm thấy {len(final_results_to_display)} mục liên quan, nhưng không có thông tin chính xác về '{cau_hoi}'. Bạn có thể hỏi rõ hơn không?",
                                "success": True
                            }
                    else:
                        return {
                            "type": "text",
                            "content": llm_answer,
                            "success": True
                        }
                    
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "type": "text",
                "content": f"❌ Lỗi RAG (V96): {e}",
                "success": False
            }
        finally:
            # --- 🚀 PERFORMANCE SUMMARY (V104) 🚀 ---
            total_time = time.time() - perf_start
            
            classify_time = perf_times.get('classify', 0)
            embed_time = perf_times.get('embeddings', 0)
            chroma_time = perf_times.get('chroma', 0)
            sentence_window_time = perf_times.get('sentence_window', 0)
            sort_time = perf_times.get('sorting', 0)
            filter_time = perf_times.get('gpt_filter', 0)
            llm_answer_time = perf_times.get('llm_answer', 0)
            
            parallel_note = ""
            if classify_time > 0 and embed_time == 0:
                parallel_note = " (bao gồm Embeddings ⚡)"
            
            print(f"\n{'='*60}")
            print(f"[PERFORMANCE V111] Query: '{cau_hoi[:50]}'")
            print(f"{'='*60}")
            print(f"  GPT Classify:      {classify_time:.3f}s {'(SKIPPED ⚡)' if classify_time == 0 else parallel_note}")
            print(f"  OpenAI Embeddings: {embed_time:.3f}s {'(Song song ⚡)' if embed_time == 0 and classify_time > 0 else ''}")
            print(f"  ChromaDB Search:   {chroma_time:.3f}s")
            print(f"  Sentence Window:   {sentence_window_time:.3f}s")
            print(f"  Sorting Results:   {sort_time:.3f}s")
            print(f"  GPT Filter:        {filter_time:.3f}s")
            print(f"  LLM Answer:        {llm_answer_time:.3f}s {'(SKIPPED ⚡)' if llm_answer_time == 0 else ''}")
            print(f"  {'─'*58}")
            print(f"  TOTAL TIME:        {total_time:.3f}s")
            print(f"{'='*60}\n")
    
    # ========================================================================
    # TOOL: LUU_THONG_TIN
    # ========================================================================
    
    async def execute_luu_thong_tin(
        self,
        noi_dung: str,
        fact_key: str = None,
        fact_label: str = None,
        is_shared: bool = False
    ) -> dict:
        """
        💾 LƯU THÔNG TIN vào bộ nhớ với Sentence Window Retrieval.
        Copy từ app.py lines 6279-6442
        
        Args:
            is_shared: True = lưu data chung cho tất cả user, False = lưu riêng (default)
        """
        import time
        perf_start = time.time()
        perf_times = {}
        
        try:
            # Validate
            step_start = time.time()
            original_text = (noi_dung or "").strip()
            if not original_text:
                return {"type": "text", "content": "⚠️ Không có nội dung để lưu.", "success": False}
            perf_times['validate'] = time.time() - step_start
            
            # Load fact dict
            step_start = time.time()
            fact_dict = await asyncio.to_thread(load_user_fact_dict, self.ctx.user_id_str)
            perf_times['load_dict'] = time.time() - step_start
            
            # Auto-classify if not provided
            if not fact_key or not fact_label:
                step_start = time.time()
                # Optimization: Chỉ gửi 200 ký tự đầu cho LLM
                text_for_classification = original_text
                if len(original_text) > 200:
                    text_for_classification = original_text[:200].rsplit(' ', 1)[0] + "..."
                
                fact_key, fact_label, core_query_term = await call_llm_to_classify(
                    self.ctx.llm_logic, text_for_classification, fact_dict
                )
                perf_times['gpt_classify'] = time.time() - step_start
                print(f"[luu_thong_tin] GPT phân loại: Key='{fact_key}', Label='{fact_label}'")
            else:
                core_query_term = None
                perf_times['gpt_classify'] = 0
            
            # Prepare metadata
            step_start = time.time()
            current_timestamp_iso = datetime.now(VN_TZ).isoformat()
            parent_id = f"parent_{self.ctx.user_id_str}_{uuid.uuid4().hex[:8]}"
            
            parent_metadata = {
                "user_id": "SHARED" if is_shared else self.ctx.user_email,
                "is_shared": is_shared,
                "fact_key": fact_key,
                "fact_label": fact_label,
                "file_type": "text",
                "timestamp": current_timestamp_iso,
                "entry_type": "parent_doc",
                "parent_id": parent_id,
                "full_content": original_text
            }
            
            parent_placeholder = f"[PARENT] {fact_label}: {original_text[:100]}..."
            perf_times['prepare'] = time.time() - step_start
            
            # Split into chunks
            step_start = time.time()
            text_splitter = get_text_splitter()
            small_chunks = text_splitter.split_text(original_text)
            perf_times['split'] = time.time() - step_start
            
            # Prepare chunks metadata
            chunks_to_save = [parent_placeholder]
            metadatas_to_save = [parent_metadata]
            
            for idx, chunk in enumerate(small_chunks):
                chunk_meta = {
                    "user_id": "SHARED" if is_shared else self.ctx.user_email,
                    "is_shared": is_shared,
                    "fact_key": fact_key,
                    "fact_label": fact_label,
                    "file_type": "text",
                    "timestamp": current_timestamp_iso,
                    "entry_type": "search_chunk",
                    "parent_id": parent_id,
                    "chunk_index": idx
                }
                chunks_to_save.append(chunk)
                metadatas_to_save.append(chunk_meta)
            
            print(f"[luu_thong_tin] Lưu 1 parent + {len(small_chunks)} chunks ({len(original_text)} chars)")
            
            # Save to vectorstore
            step_start = time.time()
            await asyncio.to_thread(
                self.ctx.vectorstore.add_texts,
                texts=chunks_to_save,
                metadatas=metadatas_to_save
            )
            perf_times['chroma_add'] = time.time() - step_start
            
            # Update fact cache
            step_start = time.time()
            if core_query_term and core_query_term.strip().lower() != "all":
                cache_key = core_query_term.strip().lower()
                fact_dict[cache_key] = {"key": fact_key, "label": fact_label}
                await asyncio.to_thread(save_user_fact_dict, self.ctx.user_id_str, fact_dict)
                print(f"[luu_thong_tin] Đã cập nhật cache: '{cache_key}' -> '{fact_key}'")
            perf_times['save_dict'] = time.time() - step_start
            
            # Performance summary
            total_time = time.time() - perf_start
            print(f"\n{'='*60}")
            print(f"[PERFORMANCE] luu_thong_tin")
            print(f"{'='*60}")
            print(f"  Validate:         {perf_times.get('validate', 0):.3f}s")
            print(f"  Load dict:        {perf_times.get('load_dict', 0):.3f}s")
            print(f"  GPT Classify:     {perf_times.get('gpt_classify', 0):.3f}s")
            print(f"  Prepare:          {perf_times.get('prepare', 0):.3f}s")
            print(f"  Split:            {perf_times.get('split', 0):.3f}s")
            print(f"  ChromaDB add:     {perf_times.get('chroma_add', 0):.3f}s")
            print(f"  Save dict:        {perf_times.get('save_dict', 0):.3f}s")
            print(f"  {'─'*58}")
            print(f"  TOTAL:            {total_time:.3f}s")
            print(f"{'='*60}\n")
            
            shared_text = " (📢 Data chung - tất cả user)" if is_shared else ""
            return {
                "type": "text",
                "content": (
                    f"✅ Đã lưu ghi chú thành công{shared_text}!\n\n"
                    f"**Chủ đề:** {fact_label}\n"
                    f"**Số ký tự:** {len(original_text)}\n"
                    f"**Sentence Window:** 1 parent + {len(small_chunks)} chunks\n"
                    f"**Thời gian:** {total_time:.2f}s"
                ),
                "success": True,
                "fact_key": fact_key,
                "fact_label": fact_label,
                "chunks_count": len(small_chunks),
                "is_shared": is_shared
            }
        
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "type": "text",
                "content": f"❌ LỖI LƯU: {e}",
                "success": False,
                "error": str(e)
            }
    
    # ========================================================================
    # TOOL: XEM_DANH_SACH_CONG_VIEC
    # ========================================================================
    
    async def execute_xem_danh_sach_cong_viec(self, filter_status: str = "uncompleted") -> dict:
        """📋 XEM DANH SÁCH CÔNG VIỆC"""
        try:
            # Get tasks
            if filter_status == "uncompleted":
                all_tasks = await asyncio.to_thread(
                    tm.get_tasks,
                    user_email=self.ctx.user_email,
                    status=None
                )
                tasks = [t for t in all_tasks if t.get("status") != "completed"]
            elif filter_status == "completed":
                tasks = await asyncio.to_thread(
                    tm.get_tasks,
                    user_email=self.ctx.user_email,
                    status="completed"
                )
            else:
                tasks = await asyncio.to_thread(
                    tm.get_tasks,
                    user_email=self.ctx.user_email,
                    status=None
                )
            
            if not tasks:
                return {
                    "type": "text",
                    "content": f"📭 Không có công việc nào ({filter_status})",
                    "success": True
                }
            
            # Get stats
            stats = await asyncio.to_thread(tm.get_task_stats, self.ctx.user_email)
            
            # Prepare data for grid
            tasks_data = []
            for task in tasks:
                due_date = task.get('due_date')
                if due_date and isinstance(due_date, datetime):
                    due_date_str = due_date.strftime('%d/%m/%Y %H:%M')
                else:
                    due_date_str = str(due_date) if due_date else ''
                
                tasks_data.append({
                    "id": task['id'],
                    "title": task['title'],
                    "description": task.get('description', ''),
                    "due_date": due_date_str,
                    "priority": task.get('priority', 'medium'),
                    "tags": task.get('tags', []),
                    "is_completed": task.get('is_completed', False),
                    "recurrence_rule": task.get('recurrence_rule', ''),
                    "assigned_to": task.get('assigned_to', ''),
                    "user_email": self.ctx.user_email,
                    "acknowledgments": []
                })
            
            # Return grid data (app.py sẽ convert thành CustomElement)
            return {
                "type": "grid",
                "content": f"📋 **Tìm thấy {len(tasks)} công việc ({filter_status})**",
                "grid_type": "TaskGrid",
                "grid_props": {
                    "title": f"📋 Danh sách công việc ({filter_status})",
                    "tasks": tasks_data,
                    "stats": stats
                },
                "success": True
            }
        
        except Exception as e:
            return {
                "type": "text",
                "content": f"❌ Lỗi: {e}",
                "success": False,
                "error": str(e)
            }
    
    # ========================================================================
    # TOOL: TAO_CONG_VIEC
    # ========================================================================
    
    async def execute_tao_cong_viec(
        self,
        title: str,
        due_date: str,
        description: str = "",
        priority: str = "medium",
        tags: str = "",
        assigned_to_email: str = ""  # Simplified: nhận trực tiếp email thay vì tên
    ) -> dict:
        """
        ➕ TẠO CÔNG VIỆC MỚI (Simplified for API)
        
        Simplified version - không có UI interaction, nhận trực tiếp email.
        Copy logic từ app.py lines 6742-6950
        """
        try:
            # 1. Parse due date using LLM
            due_datetime = await parse_when_to_dt(due_date, self.ctx.llm_logic)
            
            # 2. Auto-extract tags from title using LLM
            tags_list = []
            if tags:
                # User provided tags
                tags_list = [t.strip() for t in tags.split(',') if t.strip()]
            else:
                # Auto-extract using LLM
                try:
                    extract_prompt = f"""
Phân tích tiêu đề công việc sau và xác định DANH MỤC (category) chính của nó.
Chỉ trả về 1-3 tag ngắn gọn để PHÂN LOẠI công việc, KHÔNG phải từ khóa chi tiết.

Các danh mục gợi ý:
- Cá nhân (personal): việc cá nhân, sức khỏe, học tập
- Gia đình (family): con cái, bố mẹ, họ hàng
- Công việc (work): dự án, họp, báo cáo, deadline
- Khách hàng (customer): họp khách, gặp đối tác
- Tài chính (finance): thanh toán, hóa đơn, ngân hàng
- Mua sắm (shopping): đi chợ, mua đồ
- Sự kiện (event): sinh nhật, lễ hội, tiệc

Tiêu đề: {title}

Ví dụ:
- "Họp khách hàng ABC về dự án X" → work, customer
- "Nộp báo cáo tháng 11" → work
- "Đi học lúc 10h" → personal
- "Cho con đi học" → family
- "Thanh toán tiền điện" → finance
- "Đi chợ mua rau" → shopping

Chỉ trả về các tag (1-3 tag), cách nhau bởi dấu phẩy:"""
                    
                    llm_response = await self.ctx.llm_logic.ainvoke(extract_prompt)
                    tags_text = llm_response.content.strip()
                    tags_list = [t.strip() for t in tags_text.split(',') if t.strip()][:3]  # Max 3 tags
                    print(f"[Auto-Tags] Extracted from '{title}': {tags_list}")
                except Exception as e:
                    print(f"[Auto-Tags] Failed to extract: {e}")
                    tags_list = []
            
            # 3. Create task
            task_id = await asyncio.to_thread(
                tm.create_task,
                user_email=self.ctx.user_email,
                title=title,
                description=description or None,
                due_date=due_datetime,
                priority=priority.lower(),
                tags=tags_list,
                assigned_to=assigned_to_email if assigned_to_email else None,
                assigned_by=self.ctx.user_email
            )
            
            # 4. Return success message
            assigned_info = f"\n👥 Giao cho: {assigned_to_email}" if assigned_to_email else ""
            
            return {
                "type": "text",
                "content": (
                    f"✅ **Đã tạo công việc #{task_id}**\n\n"
                    f"📋 **{title}**\n"
                    f"⏰ Hạn: {due_datetime.strftime('%d/%m/%Y %H:%M')}\n"
                    f"🎯 Priority: {priority.upper()}\n"
                    f"🏷️ Tags: {', '.join(tags_list) if tags_list else 'None'}"
                    f"{assigned_info}"
                ),
                "success": True,
                "task_id": task_id
            }
            
        except Exception as e:
            return {
                "type": "text",
                "content": f"❌ Lỗi tạo công việc: {e}",
                "success": False,
                "error": str(e)
            }
    
    # ========================================================================
    # TOOL: DANH_DAU_HOAN_THANH
    # ========================================================================
    
    async def execute_danh_dau_hoan_thanh(self, task_id: int) -> dict:
        """✅ ĐÁNH DẤU CÔNG VIỆC HOÀN THÀNH"""
        try:
            # Mark task as completed
            success = await asyncio.to_thread(
                tm.complete_task,
                task_id=task_id,
                user_email=self.ctx.user_email
            )
            
            if success:
                return {
                    "type": "text",
                    "content": f"✅ Đã đánh dấu task #{task_id} hoàn thành!",
                    "success": True
                }
            else:
                return {
                    "type": "text",
                    "content": f"⚠️ Không tìm thấy task #{task_id}",
                    "success": False
                }
                
        except Exception as e:
            return {
                "type": "text",
                "content": f"❌ Lỗi: {e}",
                "success": False,
                "error": str(e)
            }
    
    # ========================================================================
    # TOOL: TIM_KIEM_FILE
    # ========================================================================
    
    async def execute_tim_kiem_file(self, tu_khoa: str) -> dict:
        """
        🔍 TÌM KIẾM file/ảnh theo TÊN CỤ THỂ (exact name match).
        
        ✅ DÙNG KHI user muốn TÌM file có TÊN CHÍNH XÁC:
        - "cho tôi file có tên 2022" → tu_khoa = "2022"
        - "cho tôi file ds 2022" → tu_khoa = "ds 2022"  
        - "file báo cáo tháng 5" → tu_khoa = "báo cáo tháng 5"
        - "tìm file tên là xyz" → tu_khoa = "xyz"
        
        ❌ KHÔNG DÙNG khi:
        - User hỏi về CHỦ ĐỀ/NỘI DUNG (dùng hoi_thong_tin): "hình về du lịch"
        - User muốn xem TẤT CẢ file (dùng xem_danh_sach_file)
        
        Trả về file/ảnh có TÊN khớp nhất.
        """
        try:
            # B1. TÌM bằng file_manager.search_files_by_name
            candidates = await asyncio.to_thread(
                file_manager.search_files_by_name,
                vectorstore=self.ctx.vectorstore,
                embeddings=self.ctx.embeddings,
                llm=self.ctx.llm_logic,
                name_query=tu_khoa,
                user_id=self.ctx.user_email,
                max_results=20
            )
            
            # Filter: Chỉ giữ lại file TỒN TẠI thực tế
            valid_candidates = []
            for c in candidates:
                file_path = c.get("file_path", "")
                if file_path and os.path.isfile(file_path):
                    valid_candidates.append(c)
                else:
                    print(f"[tim_kiem_file] Skip file không tồn tại: {c.get('original_name')} ({file_path})")
            
            candidates = valid_candidates
            
            if not candidates:
                return {
                    "type": "text",
                    "content": f"⚠️ Không tìm thấy file/ảnh nào khớp với '{tu_khoa}' (hoặc file đã bị xóa).",
                    "success": False
                }
            
            # B2. Nếu có NHIỀU kết quả → LLM lọc chọn 1
            if len(candidates) > 1:
                print(f"[tim_kiem_file] Tìm thấy {len(candidates)} candidates, dùng LLM chọn best match...")
                
                list_str = "\n".join([
                    f"{i+1}. {c.get('original_name', 'Unknown')} (timestamp: {c.get('timestamp_str', 'N/A')})"
                    for i, c in enumerate(candidates[:10])
                ])
                
                filter_prompt = f"""User tìm kiếm: "{tu_khoa}"

Danh sách file tìm thấy:
{list_str}

Chọn file KHỚP NHẤT (trả về số thứ tự 1-{min(len(candidates), 10)}). 
Nếu không chắc chắn, chọn file CÓ NĂM/NGÀY khớp hoặc tên gần giống nhất.
Chỉ trả về 1 số, không giải thích."""

                resp = await self.ctx.llm_logic.ainvoke(filter_prompt)
                choice_text = resp.content.strip()
                
                try:
                    choice_idx = int(choice_text) - 1
                    if 0 <= choice_idx < len(candidates):
                        best_match = candidates[choice_idx]
                        print(f"[tim_kiem_file] LLM chọn #{choice_idx+1}: {best_match.get('original_name')}")
                    else:
                        print(f"[tim_kiem_file] LLM trả về index ngoài range, lấy đầu tiên")
                        best_match = candidates[0]
                except:
                    print(f"[tim_kiem_file] LLM không trả về số, lấy đầu tiên")
                    best_match = candidates[0]
            else:
                best_match = candidates[0]
            
            # B3. Trả về thông tin file
            saved_path = best_match.get("file_path", "")
            original_name = best_match.get("original_name", tu_khoa)
            is_image = best_match.get("type") == "[IMAGE]"
            
            if not saved_path:
                return {
                    "type": "text",
                    "content": f"❌ Không tìm thấy đường dẫn file cho '{original_name}'.",
                    "success": False
                }
            
            # Fix extension nếu thiếu
            orig_ext = os.path.splitext(original_name)[1]
            if orig_ext and not saved_path.endswith(orig_ext):
                saved_path_with_ext = saved_path + orig_ext
                
                if os.path.isfile(saved_path) and not os.path.exists(saved_path_with_ext):
                    try:
                        import shutil
                        shutil.copy2(saved_path, saved_path_with_ext)
                        print(f"[tim_kiem_file] Đã copy file sang tên có extension: {saved_path_with_ext}")
                        saved_path = saved_path_with_ext
                    except Exception as e:
                        print(f"[tim_kiem_file] Lỗi khi copy file: {e}")
                elif os.path.exists(saved_path_with_ext):
                    saved_path = saved_path_with_ext
            
            if not os.path.isfile(saved_path):
                return {
                    "type": "text",
                    "content": f"❌ File '{original_name}' không tồn tại (path: {saved_path}).",
                    "success": False
                }
            
            # Return file data (API mode)
            saved_name = os.path.basename(saved_path)
            file_url = f"/public/files/{saved_name}"
            
            return {
                "type": "file",
                "content": f"Tìm thấy: **{original_name}**",
                "file_data": {
                    "original_name": original_name,
                    "saved_path": saved_path,
                    "saved_name": saved_name,
                    "file_url": file_url,
                    "is_image": is_image,
                    "type": best_match.get("type", "[FILE]")
                },
                "success": True
            }
                
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "type": "text",
                "content": f"❌ Lỗi khi tìm file: {e}",
                "success": False,
                "error": str(e)
            }
    
    # ========================================================================
    # TOOL: XOA_FILE
    # ========================================================================
    
    async def execute_xoa_file(self, tu_khoa: str) -> dict:
        """
        🗑️ XÓA FILE/ẢNH đã lưu theo tên.
        
        ✅ DÙNG KHI user muốn XÓA file cụ thể:
        - "xóa file báo cáo 2024"
        - "xóa ảnh du lịch"
        - "delete file ds 2022"
        
        Tìm file theo tên, sau đó xóa cả metadata và file vật lý.
        """
        try:
            # B1. TÌM file bằng search_files_by_name
            print(f"[xoa_file] Tìm file: '{tu_khoa}'")
            candidates = await asyncio.to_thread(
                file_manager.search_files_by_name,
                vectorstore=self.ctx.vectorstore,
                embeddings=self.ctx.embeddings,
                llm=self.ctx.llm_logic,
                name_query=tu_khoa,
                user_id=self.ctx.user_email,
                max_results=10
            )
            
            # Filter: Chỉ giữ file tồn tại
            valid_candidates = []
            for c in candidates:
                file_path = c.get("file_path", "")
                if file_path and os.path.isfile(file_path):
                    valid_candidates.append(c)
            
            candidates = valid_candidates
            
            if not candidates:
                return {
                    "type": "text",
                    "content": f"⚠️ Không tìm thấy file/ảnh nào khớp với '{tu_khoa}'.",
                    "success": False
                }
            
            # B2. Nếu có NHIỀU kết quả → LLM chọn 1
            if len(candidates) > 1:
                print(f"[xoa_file] Tìm thấy {len(candidates)} candidates, dùng LLM chọn best match...")
                
                list_str = "\n".join([
                    f"{i+1}. {c.get('original_name', 'Unknown')} (timestamp: {c.get('timestamp_str', 'N/A')})"
                    for i, c in enumerate(candidates[:10])
                ])
                
                filter_prompt = f"""User muốn xóa file: "{tu_khoa}"

Danh sách file tìm thấy:
{list_str}

Chọn file KHỚP NHẤT để XÓA (trả về số thứ tự 1-{min(len(candidates), 10)}). 
Nếu không chắc chắn, chọn file CÓ NĂM/NGÀY khớp hoặc tên gần giống nhất.
Chỉ trả về 1 số, không giải thích."""

                resp = await self.ctx.llm_logic.ainvoke(filter_prompt)
                choice_text = resp.content.strip()
                
                try:
                    choice_idx = int(choice_text) - 1
                    if 0 <= choice_idx < len(candidates):
                        file_to_delete = candidates[choice_idx]
                        print(f"[xoa_file] LLM chọn #{choice_idx+1}: {file_to_delete.get('original_name')}")
                    else:
                        print(f"[xoa_file] LLM trả về index ngoài range, lấy đầu tiên")
                        file_to_delete = candidates[0]
                except:
                    print(f"[xoa_file] LLM không trả về số, lấy đầu tiên")
                    file_to_delete = candidates[0]
            else:
                file_to_delete = candidates[0]
            
            # B3. Xóa file bằng file_manager.delete_file_by_id
            file_id = file_to_delete.get("id", "")
            original_name = file_to_delete.get("original_name", tu_khoa)
            
            if not file_id:
                return {
                    "type": "text",
                    "content": f"❌ Không tìm thấy ID của file '{original_name}'.",
                    "success": False
                }
            
            print(f"[xoa_file] Đang xóa file ID: {file_id} ({original_name})")
            
            # Xóa file (cả metadata và file vật lý)
            delete_result = await asyncio.to_thread(
                file_manager.delete_file_by_id,
                vectorstore=self.ctx.vectorstore,
                file_id=file_id,
                delete_physical_file=True
            )
            
            if delete_result.get("success"):
                return {
                    "type": "text",
                    "content": f"✅ Đã xóa file: **{original_name}**",
                    "success": True,
                    "deleted_file": original_name
                }
            else:
                return {
                    "type": "text",
                    "content": delete_result.get("message", f"❌ Lỗi khi xóa file '{original_name}'"),
                    "success": False
                }
                
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "type": "text",
                "content": f"❌ Lỗi khi xóa file: {e}",
                "success": False,
                "error": str(e)
            }

    async def execute_luu_file(
        self,
        file_path: str,
        original_name: str,
        user_note: str = "",
        fact_key: str = "",
        fact_label: str = "",
        process_content: bool = True
    ) -> dict:
        """
        💾 LƯU FILE vào hệ thống (upload file từ API).
        
        ✅ DÙNG KHI user muốn UPLOAD/LƯU file mới:
        - Upload file từ API
        - Lưu file đã có sẵn vào hệ thống
        
        Args:
            file_path: Đường dẫn file tạm (từ API upload)
            original_name: Tên file gốc
            user_note: Ghi chú của user (tùy chọn)
            fact_key: Khóa phân loại (tùy chọn, sẽ auto-classify nếu rỗng)
            fact_label: Nhãn hiển thị (tùy chọn)
            process_content: True = xử lý nội dung (chunk), False = chỉ lưu metadata
        
        Returns:
            {
                "type": "text",
                "content": "✅ Đã lưu file: ...",
                "success": True,
                "file_data": {...}
            }
        """
        try:
            import mimetypes
            
            # Validate file exists
            if not os.path.isfile(file_path):
                return {
                    "type": "text",
                    "content": f"❌ File không tồn tại: {file_path}",
                    "success": False
                }
            
            # Detect MIME type
            mime_type, _ = mimetypes.guess_type(original_name)
            if not mime_type:
                mime_type = "application/octet-stream"
            
            # Auto-classify nếu chưa có fact_key
            if not fact_key or not fact_label:
                print(f"[luu_file] Auto-classify fact_key cho file: {original_name}")
                
                classify_prompt = f"""Phân loại file này vào 1 trong các nhóm sau:

File: {original_name}
User note: {user_note}

Các nhóm:
- work: Công việc, báo cáo, tài liệu làm việc
- personal: Cá nhân, gia đình, du lịch
- study: Học tập, khóa học, giáo dục
- finance: Tài chính, ngân hàng, hóa đơn
- general: Khác

Trả về ĐÚNG 1 từ khóa (work/personal/study/finance/general), không giải thích."""

                resp = await self.ctx.llm_logic.ainvoke(classify_prompt)
                fact_key = resp.content.strip().lower()
                
                # Map fact_key to fact_label
                label_map = {
                    "work": "Công việc",
                    "personal": "Cá nhân",
                    "study": "Học tập",
                    "finance": "Tài chính",
                    "general": "Chung"
                }
                fact_label = label_map.get(fact_key, "Chung")
                
                print(f"[luu_file] Classified as: {fact_key} ({fact_label})")
            
            # Upload file using file_manager
            print(f"[luu_file] Uploading file: {original_name} (process_content={process_content})")
            
            result = await asyncio.to_thread(
                file_manager.upload_file,
                vectorstore=self.ctx.vectorstore,
                embeddings=self.ctx.embeddings,
                src_path=file_path,
                original_name=original_name,
                user_note=user_note,
                user_id=self.ctx.user_email,
                fact_key=fact_key,
                fact_label=fact_label,
                mime_type=mime_type,
                process_content=process_content
            )
            
            if result.get("success"):
                chunks_count = result.get("chunks_count", 0)
                file_url = f"/public/files/{result['file_name']}"
                
                # Build response message
                if chunks_count > 0:
                    content = f"✅ Đã lưu và xử lý file: **{original_name}** ({chunks_count} chunks, Label: {fact_label})"
                else:
                    content = f"✅ Đã lưu file: **{original_name}** (Label: {fact_label})"
                
                return {
                    "type": "file",
                    "content": content,
                    "success": True,
                    "file_data": {
                        "original_name": original_name,
                        "saved_path": result["file_path"],
                        "file_url": file_url,
                        "chunks_count": chunks_count,
                        "fact_key": fact_key,
                        "fact_label": fact_label,
                        "is_image": mime_type.startswith("image/")
                    }
                }
            else:
                return {
                    "type": "text",
                    "content": result.get("message", f"❌ Lỗi khi lưu file '{original_name}'"),
                    "success": False
                }
                
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "type": "text",
                "content": f"❌ Lỗi khi lưu file: {e}",
                "success": False,
                "error": str(e)
            }

    async def execute_xem_ghi_chu(
        self,
        filter_type: str = "all",
        limit: int = 50,
        include_shared: bool = True
    ) -> dict:
        """
        📝 XEM GHI CHÚ - Liệt kê tất cả ghi chú của user.
        
        ✅ DÙNG KHI user muốn:
        - Xem danh sách ghi chú
        - Liệt kê notes đã lưu
        - Kiểm tra memory/notes
        
        Args:
            filter_type: Loại filter ("all", "recent", etc.) - chưa implement
            limit: Số lượng tối đa (mặc định 50)
            include_shared: True = bao gồm data chung, False = chỉ data riêng (default: True)
        
        Returns:
            {
                "type": "note_list",
                "content": "Tìm thấy X ghi chú:",
                "notes": [...],
                "success": True
            }
        """
        try:
            # Lấy tất cả notes từ note_manager
            print(f"[xem_ghi_chu] Fetching notes for user: {self.ctx.user_email}, limit={limit}")
            
            notes = await asyncio.to_thread(
                note_manager.list_all_notes,
                vectorstore=self.ctx.vectorstore,
                limit=limit
            )
            
            # Filter theo user (bao gồm data chung nếu include_shared=True)
            if include_shared:
                user_notes = [
                    note for note in notes
                    if note.get("metadata", {}).get("user_id") in [self.ctx.user_email, "SHARED"]
                ]
            else:
                user_notes = [
                    note for note in notes
                    if note.get("metadata", {}).get("user_id") == self.ctx.user_email
                ]
            
            if not user_notes:
                return {
                    "type": "text",
                    "content": "📝 Bạn chưa có ghi chú nào.",
                    "success": True,
                    "notes": []
                }
            
            # Sort by timestamp (mới nhất lên đầu)
            user_notes.sort(
                key=lambda x: x.get("metadata", {}).get("timestamp", ""),
                reverse=True
            )
            
            # Build response
            note_list = []
            for i, note in enumerate(user_notes[:limit]):
                content = note.get("content", "")
                metadata = note.get("metadata", {})
                note_id = note.get("id", "")
                
                # Truncate nội dung nếu quá dài
                preview = content[:200] + ("..." if len(content) > 200 else "")
                
                # Đánh dấu shared note
                is_shared = metadata.get("user_id") == "SHARED"
                
                note_list.append({
                    "id": note_id,
                    "content": content,
                    "preview": preview,
                    "timestamp": metadata.get("timestamp", ""),
                    "fact_key": metadata.get("fact_key", ""),
                    "fact_label": metadata.get("fact_label", ""),
                    "is_shared": is_shared
                })
            
            # Format response
            content_lines = [f"📝 Tìm thấy **{len(note_list)}** ghi chú:\n"]
            for i, note in enumerate(note_list[:10]):  # Chỉ hiển thị 10 đầu
                shared_mark = "📢 " if note.get("is_shared") else ""
                content_lines.append(f"{i+1}. {shared_mark}{note['preview']}")
            
            if len(note_list) > 10:
                content_lines.append(f"\n... và {len(note_list) - 10} ghi chú khác.")
            
            return {
                "type": "note_list",
                "content": "\n".join(content_lines),
                "success": True,
                "notes": note_list,
                "total": len(note_list)
            }
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "type": "text",
                "content": f"❌ Lỗi khi xem ghi chú: {e}",
                "success": False,
                "error": str(e)
            }


    async def execute_tao_ghi_chu(
        self,
        content: str,
        fact_key: str = "",
        fact_label: str = "",
        is_shared: bool = False
    ) -> dict:
        """
        📝 TẠO GHI CHÚ - Lưu ghi chú mới vào vectorstore.
        
        ✅ DÙNG KHI user muốn:
        - Lưu ghi chú/note mới
        - Tạo note nhắc nhở
        - Ghi nhớ thông tin đơn giản
        - "Tạo note chung", "Ghi chú cho mọi người" → is_shared=True
        
        Args:
            content: Nội dung ghi chú
            fact_key: Khóa phân loại (optional, auto-classify nếu rỗng)
            fact_label: Nhãn hiển thị (optional)
        
        Returns:
            {
                "type": "text",
                "content": "✅ Đã lưu ghi chú",
                "success": True,
                "note_id": "..."
            }
        """
        try:
            # Auto-classify fact_key/fact_label nếu rỗng
            if not fact_key or not fact_label:
                print(f"[tao_ghi_chu] Auto-classifying fact_key/label for: {content[:50]}...")
                classified_key, classified_label, _ = await call_llm_to_classify(
                    llm=self.ctx.llm_logic,
                    question=content,
                    fact_map=self.ctx.fact_dict
                )
                
                if not fact_key:
                    fact_key = classified_key
                if not fact_label:
                    fact_label = classified_label
            
            # Tạo timestamp
            timestamp_str = datetime.now(VN_TZ).isoformat()
            
            # Call note_manager.save_note()
            print(f"[tao_ghi_chu] Saving note: {content[:100]}... [fact_key={fact_key}, fact_label={fact_label}]")
            
            note_id = await asyncio.to_thread(
                note_manager.save_note,
                vectorstore=self.ctx.vectorstore,
                content=content,
                user_id="SHARED" if is_shared else self.ctx.user_email,
                fact_key=fact_key,
                fact_label=fact_label,
                timestamp_str=timestamp_str,
                is_shared=is_shared
            )
            
            if note_id:
                shared_text = " 📢 (Data chung)" if is_shared else ""
                return {
                    "type": "text",
                    "content": f"✅ Đã lưu ghi chú{shared_text} (ID: {note_id[:8]}..., Label: {fact_label})",
                    "success": True,
                    "note_id": note_id,
                    "fact_key": fact_key,
                    "fact_label": fact_label,
                    "is_shared": is_shared
                }
            else:
                return {
                    "type": "text",
                    "content": "❌ Lỗi khi lưu ghi chú",
                    "success": False
                }
        
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "type": "text",
                "content": f"❌ Lỗi khi tạo ghi chú: {e}",
                "success": False,
                "error": str(e)
            }


    async def execute_xoa_ghi_chu(
        self,
        note_query: str
    ) -> dict:
        """
        🗑️ XÓA GHI CHÚ - Tìm và xóa ghi chú theo nội dung.
        
        ✅ DÙNG KHI user muốn:
        - Xóa ghi chú
        - Xóa note
        - Xóa thông tin đã lưu
        
        Args:
            note_query: Nội dung/từ khóa để tìm ghi chú cần xóa
        
        Returns:
            {
                "type": "text",
                "content": "✅ Đã xóa ghi chú: ...",
                "success": True,
                "deleted_count": 1
            }
        """
        try:
            # Tìm notes khớp với query (dùng vector search + LLM filter)
            print(f"[xoa_ghi_chu] Searching notes to delete: {note_query}")
            
            notes_found = await asyncio.to_thread(
                note_manager.find_notes_by_content,
                vectorstore=self.ctx.vectorstore,
                embeddings=self.ctx.embeddings,
                llm=self.ctx.llm_logic,
                content_query=note_query,
                max_results=20
            )
            
            # Filter theo user
            user_notes = [
                note for note in notes_found
                if note.get("metadata", {}).get("user_id") == self.ctx.user_email
            ]
            
            if not user_notes:
                return {
                    "type": "text",
                    "content": f"ℹ️ Không tìm thấy ghi chú nào khớp với '{note_query}'",
                    "success": True,
                    "deleted_count": 0
                }
            
            # Nếu tìm thấy nhiều notes, xóa note đầu tiên (có thể cải thiện sau)
            # TODO: Return list cho user chọn (nếu cần UI interaction)
            note_to_delete = user_notes[0]
            note_id = note_to_delete.get("id")
            note_metadata = note_to_delete.get("metadata", {})
            note_content = note_to_delete.get("content", "")[:100]
            
            print(f"[xoa_ghi_chu] Deleting note ID: {note_id}, content: {note_content}...")
            
            # Xóa note
            success = await asyncio.to_thread(
                note_manager.delete_note_by_id,
                vectorstore=self.ctx.vectorstore,
                note_id=note_id,
                metadata=note_metadata
            )
            
            if success:
                msg = f"✅ Đã xóa ghi chú: {note_content}..."
                if len(user_notes) > 1:
                    msg += f"\n(Còn {len(user_notes) - 1} ghi chú tương tự chưa xóa)"
                
                return {
                    "type": "text",
                    "content": msg,
                    "success": True,
                    "deleted_count": 1,
                    "deleted_note_id": note_id
                }
            else:
                return {
                    "type": "text",
                    "content": "❌ Lỗi khi xóa ghi chú",
                    "success": False
                }
        
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "type": "text",
                "content": f"❌ Lỗi khi xóa ghi chú: {e}",
                "success": False,
                "error": str(e)
            }
    
    # ========================================================================
    # TOOL: TAO_LOI_NHAC - Create Reminder
    # ========================================================================
    
    async def execute_tao_loi_nhac(
        self,
        noi_dung_nhac: str,
        thoi_gian: str,
        escalate: bool = False
    ) -> dict:
        """
        ⏰ TẠO LỜI NHẮC - Schedule a reminder/notification
        
        Supports:
        - One-time reminders (specific datetime)
        - Interval reminders (every X seconds/minutes/hours)
        - Cron reminders (daily, weekly)
        - Escalation reminders (repeat every 5s if not acknowledged)
        
        Args:
            noi_dung_nhac: Reminder message content
            thoi_gian: When/how often to remind (e.g., "ngày mai 10h", "mỗi 30 giây", "hàng ngày 8h")
            escalate: Enable escalation (repeat if not acknowledged)
        
        Returns:
            {
                "type": "text",
                "content": "⏰ ĐÃ LÊN LỊCH: ...",
                "success": True,
                "reminder_id": "job_id",
                "scheduled_time": "..."
            }
        """
        from .tools.reminder_tools import execute_tao_loi_nhac
        return await execute_tao_loi_nhac(self.ctx, noi_dung_nhac, thoi_gian, escalate)
    
    # ========================================================================
    # TOOL: XEM_LOI_NHAC - List Reminders
    # ========================================================================
    
    async def execute_xem_loi_nhac(self) -> dict:
        """
        📋 XEM LỜI NHẮC - List all active reminders for current user
        
        Returns:
            {
                "type": "reminder_list",
                "content": "⏰ Danh sách X nhắc nhở:\n...",
                "success": True,
                "reminders": [...],
                "total": X
            }
        """
        from .tools.reminder_tools import execute_xem_loi_nhac
        return await execute_xem_loi_nhac(self.ctx)
    
    # ========================================================================
    # TOOL: XOA_LOI_NHAC - Delete Reminders
    # ========================================================================
    
    async def execute_xoa_loi_nhac(self, noi_dung_nhac_nho: str) -> dict:
        """
        🗑️ XÓA LỜI NHẮC - Find and delete reminders matching query
        
        Args:
            noi_dung_nhac_nho: Query text to find reminders to delete
        
        Returns:
            {
                "type": "text",
                "content": "✅ Đã xóa X nhắc nhở",
                "success": True,
                "deleted_count": X,
                "deleted_ids": [...]
            }
        """
        from .tools.reminder_tools import execute_xoa_loi_nhac
        return await execute_xoa_loi_nhac(self.ctx, noi_dung_nhac_nho)
    
    # ========================================================================
    # TOOL: TIM_SAN_PHAM - Product Search (SELL MODE)
    # ========================================================================
    
    async def execute_tim_san_pham(self, tu_khoa: str, limit: int = 20) -> dict:
        """
        🛍️ TÌM SẢN PHẨM - Search products in OCRM system (SELL mode only)
        
        Args:
            tu_khoa: Search keyword (product name or code)
            limit: Maximum number of products to return (default: 20)
        
        Returns:
            {
                "type": "text",
                "content": "✅ Tìm thấy X sản phẩm...",
                "success": True,
                "products": [...],
                "count": X
            }
        """
        from .tools.product_tools import execute_tim_san_pham
        return await execute_tim_san_pham(self.ctx, tu_khoa, limit)

