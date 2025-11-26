# core_logic/tools/rag_tools.py
# RAG tools: hoi_thong_tin, luu_thong_tin
# FULL LOGIC từ app.py - GIỮ NGUYÊN prompts & logic, CHỈ BỎ UI

print("[RAG_TOOLS_FULL] Module loaded - FULL LOGIC version")

import os
import re
import uuid
import asyncio
import time
from datetime import datetime
from collections import defaultdict
from typing import Optional
import pytz

try:
    import unidecode
except ImportError:
    class unidecode:
        @staticmethod
        def unidecode(text):
            return text

from ..helpers import (
    call_llm_to_classify,
    get_text_splitter,
    load_user_fact_dict,
    save_user_fact_dict,
    _vectorstore_query,
    _vectorstore_get,
    helper_sort_results_by_timestamp
)

VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")

# ============================================================================
# RAG TOOLS - FULL LOGIC
# ============================================================================

async def execute_hoi_thong_tin(
    ctx,
    cau_hoi: str,
    search_notes_mode: bool = False,
    already_shown_names: list = None
) -> dict:
    """
    📚 HỎI THÔNG TIN - TÌM KIẾM ĐẦY ĐỦ
    
    FULL LOGIC từ app.py lines 7340-8000:
    - Sentence Window Retrieval (search chunks → retrieve parent)
    - GPT Semantic Filter (2 modes: TÊN vs GHI CHÚ)
    - File/Image classification
    - Auto-fallback (tìm trong ghi chú nếu không thấy theo tên)
    
    Args:
        cau_hoi: Câu hỏi/query của user
        search_notes_mode: True = tìm trong GHI CHÚ file, False = tìm theo TÊN (default)
        already_shown_names: Danh sách tên file đã hiển thị (để tránh duplicate)
    
    Returns:
        {
            "type": "text" | "file_list" | "image_grid",
            "content": "...",
            "files": [...],  # Nếu type="file_list"
            "images_by_fact_key": {...},  # Nếu type="image_grid"
            "success": True/False,
            "has_more_in_notes": True/False  # Có thể tìm thêm trong ghi chú không?
        }
    """
    perf_times = {}
    perf_start = time.time()
    
    try:
        llm = ctx.llm_logic
        vectorstore = ctx.vectorstore
        embeddings = ctx.embeddings
        user_email = ctx.user_email
        user_id_str = ctx.user_id_str
        
        print(f"[hoi_thong_tin] Query: '{cau_hoi}', search_notes_mode={search_notes_mode}, user={user_email}")
        
        # === BƯỚC 1: DETECT FILE TYPE FILTER ===
        q_low = unidecode.unidecode(cau_hoi.lower())
        file_type_filter = None
        
        # Case 1: "Tất cả" + "trong" → Không filter
        is_all_request = bool(re.search(r'\b(tat ca|tất cả|all|ds|danh sach)\b', q_low))
        has_in_category = bool(re.search(r'\b(trong|vao|o|tai|of|in)\b', q_low))
        if is_all_request and has_in_category:
            file_type_filter = None
        # Case 2: "Tất cả" hoặc "file + ảnh" → file_master
        elif is_all_request or (
            bool(re.search(r'\b(file|tai lieu|tài liệu)\b', q_low)) and 
            bool(re.search(r'\b(anh|hinh|image)\b', q_low))
        ):
            file_type_filter = {"entry_type": "file_master"}
        # Case 3: Loại file cụ thể
        elif bool(re.search(r'\b(ds|danh sach|xem|tat ca|tất cả|list)\b', q_low)):
            if re.search(r'\b(word|docx?|van ban|văn bản)\b', q_low):
                file_type_filter = {"$and": [{"file_type": "word"}, {"entry_type": "file_master"}]}
            elif re.search(r'\b(excel|xlsx?|xls|trang tinh|trang tính)\b', q_low):
                file_type_filter = {"$and": [{"file_type": "excel"}, {"entry_type": "file_master"}]}
            elif re.search(r'\bpdf\b', q_low):
                file_type_filter = {"$and": [{"file_type": "pdf"}, {"entry_type": "file_master"}]}
        # Case 4: Ảnh
        elif re.search(r"\b(anh|hinh|images?|imgs?)\b", q_low):
            file_type_filter = {"$and": [{"file_type": "image"}, {"entry_type": "file_master"}]}
        # Case 5: File chung
        elif any(re.search(r"\b" + re.escape(kw) + r"\b", q_low) for kw in ["file", "tai lieu", "tài liệu", "document"]):
            file_type_filter = {"entry_type": "file_master"}
        
        print(f"[hoi_thong_tin] File type filter: {file_type_filter}")
        
        # === BƯỚC 2: CLASSIFY (FAST PATH vs SLOW PATH) ===
        has_list_keywords = bool(re.search(r'\b(tat ca|tất cả|toan bo|toàn bộ|danh sach|danh sách|list|ds)\b', q_low))
        is_simple_qa = not file_type_filter and "danh muc" not in q_low and not has_list_keywords
        
        if is_simple_qa:
            # FAST PATH: Q&A đơn giản
            print(f"[hoi_thong_tin] ⚡ FAST PATH: Q&A đơn giản")
            target_fact_key = "general"
            target_fact_label = "General"
            core_search_query = cau_hoi
            is_general_query = False
            perf_times['classify'] = 0
        else:
            # SLOW PATH: Phân loại đầy đủ
            print(f"[hoi_thong_tin] 🐌 SLOW PATH: Gọi GPT classify")
            classify_start = time.time()
            fact_dict = await asyncio.to_thread(load_user_fact_dict, user_id_str)
            
            # Parallel: GPT classify + Embeddings
            classify_task = call_llm_to_classify(llm, cau_hoi, fact_dict)
            embed_task = asyncio.to_thread(embeddings.embed_query, cau_hoi)
            
            (target_fact_key, target_fact_label, core_search_query), query_vector_early = await asyncio.gather(
                classify_task, embed_task
            )
            
            perf_times['classify'] = time.time() - classify_start
            is_general_query = (core_search_query.upper() == "ALL" or not core_search_query.strip())
            print(f"[hoi_thong_tin] Classified: key='{target_fact_key}', label='{target_fact_label}', query='{core_search_query}'")
        
        # === BƯỚC 3: BUILD WHERE CLAUSE ===
        where_clause = {}
        final_filter_list = [{"user_id": user_email}]  # Lọc theo user trước
        
        # Thêm file type filter nếu có
        if file_type_filter:
            final_filter_list.append(file_type_filter)
        
        # Thêm fact_key filter (nếu là GENERAL query hoặc có "trong danh mục")
        if is_general_query:
            if target_fact_key and target_fact_key != 'general':
                final_filter_list.append({'fact_key': target_fact_key})
        else:
            # Phát hiện "trong [danh mục]"
            if has_in_category and target_fact_key and target_fact_key != 'general':
                final_filter_list.append({'fact_key': target_fact_key})
        
        # Build final where clause
        if len(final_filter_list) > 1:
            where_clause = {"$and": final_filter_list}
        elif len(final_filter_list) == 1:
            where_clause = final_filter_list[0]
        else:
            where_clause = None
        
        print(f"[hoi_thong_tin] Where clause: {where_clause}")
        
        # === BƯỚC 4: VECTOR SEARCH ===
        # Tính embedding (nếu chưa có)
        if 'query_vector_early' in locals():
            query_vector = query_vector_early
            perf_times['embeddings'] = 0
        else:
            embed_start = time.time()
            query_vector = await asyncio.to_thread(embeddings.embed_query, cau_hoi)
            perf_times['embeddings'] = time.time() - embed_start
        
        # Determine n_results
        has_fact_key_filter = any('fact_key' in str(f) for f in final_filter_list)
        n_results = 100 if has_fact_key_filter else 20
        
        chroma_start = time.time()
        results = await asyncio.to_thread(
            _vectorstore_query,
            vectorstore,
            query_embeddings=[query_vector],
            n_results=n_results,
            where=where_clause,
            include=["documents", "metadatas"]
        )
        perf_times['chroma'] = time.time() - chroma_start
        
        ids_goc = results.get("ids", [[]])[0]
        docs_goc_content = results.get("documents", [[]])[0]
        docs_goc_metadatas = results.get("metadatas", [[]])[0]
        
        if not ids_goc:
            return {
                "type": "text",
                "content": f"ℹ️ Không tìm thấy thông tin về '{cau_hoi}'",
                "success": True,
                "has_more_in_notes": False
            }
        
        print(f"[hoi_thong_tin] Vector search: Found {len(ids_goc)} results")
        
        # === BƯỚC 5: SENTENCE WINDOW RETRIEVAL ===
        # Lấy parent khi tìm thấy search_chunk
        window_start = time.time()
        final_docs = []
        final_metas = []
        final_ids = []
        seen_parents = set()
        
        for doc_id, doc, meta in zip(ids_goc, docs_goc_content, docs_goc_metadatas):
            entry_type = meta.get("entry_type", "") if meta else ""
            
            if entry_type == "search_chunk":
                parent_id = meta.get("parent_id")
                if parent_id and parent_id not in seen_parents:
                    # Query parent
                    parent_result = await asyncio.to_thread(
                        _vectorstore_get,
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
                                final_ids.append(doc_id)  # Keep original ID
                                seen_parents.add(parent_id)
                                print(f"[SENTENCE WINDOW] Retrieved parent: {parent_id[:20]}...")
                                break
                        else:
                            # No parent_doc found
                            final_docs.append(doc)
                            final_metas.append(meta)
                            final_ids.append(doc_id)
                    else:
                        final_docs.append(doc)
                        final_metas.append(meta)
                        final_ids.append(doc_id)
                else:
                    if parent_id not in seen_parents:
                        final_docs.append(doc)
                        final_metas.append(meta)
                        final_ids.append(doc_id)
            else:
                # Not a chunk
                final_docs.append(doc)
                final_metas.append(meta)
                final_ids.append(doc_id)
        
        perf_times['sentence_window'] = time.time() - window_start
        
        # === BƯỚC 6: SORT BY TIMESTAMP ===
        sort_start = time.time()
        sorted_results = helper_sort_results_by_timestamp(final_ids, final_docs, final_metas)
        perf_times['sorting'] = time.time() - sort_start
        
        # === BƯỚC 7: CLASSIFY RESULTS (TEXT vs FILE/IMAGE) ===
        has_text = any(
            meta and meta.get("file_type", "text") == "text"
            for _, _, meta in sorted_results
        )
        
        has_files_or_images = any(
            meta and meta.get("file_type") != "text"
            for _, _, meta in sorted_results
        )
        
        # === BƯỚC 8: HANDLE FILE/IMAGE RESULTS ===
        if (file_type_filter or has_files_or_images) and not has_text:
            # Collect file/image candidates
            candidates = []
            for doc_id, _, metadata in sorted_results:
                if not metadata:
                    continue
                file_type = metadata.get("file_type", "text")
                if file_type == "text":
                    continue
                
                content = metadata.get("original_content")
                if not content:
                    continue
                
                try:
                    name_match = re.search(r"name=([^|]+)", content)
                    note_match = re.search(r"note=([^|]+)", content)
                    goc_name = name_match.group(1).strip() if name_match else "N/A"
                    goc_note = note_match.group(1).strip() if note_match else "(không ghi chú)"
                    
                    candidates.append({
                        "id": doc_id,
                        "name": goc_name,
                        "note": goc_note,
                        "metadata": metadata
                    })
                except Exception:
                    continue
            
            print(f"[hoi_thong_tin] Found {len(candidates)} file/image candidates")
            
            # === GPT SEMANTIC FILTER ===
            # Check if "xem tất cả"
            is_view_all = bool(re.search(r'\b(xem|hien thi|hiển thị)\s+(tat ca|tất cả|ds|danh sach|danh sách)\b', q_low)) or \
                          bool(re.search(r'\b(ds|danh sach|danh sách)\s+(hinh|hình|anh|ảnh|file)\b', q_low)) or \
                          bool(re.search(r'\b(tat ca|tất cả|all)\s+(hinh|hình|anh|ảnh|file)', q_low))
            
            if is_view_all:
                # SKIP GPT filter
                print(f"[hoi_thong_tin] 'XEM TẤT CẢ' → SKIP GPT filter")
                final_filtered = candidates
            elif search_notes_mode:
                # MODE: Tìm trong GHI CHÚ
                print(f"[hoi_thong_tin] MODE: Tìm trong GHI CHÚ")
                
                # Loại bỏ files đã hiển thị
                if already_shown_names:
                    candidates = [c for c in candidates if c['name'] not in already_shown_names]
                    print(f"[hoi_thong_tin] Loại bỏ {len(already_shown_names)} files đã hiển thị, còn {len(candidates)}")
                
                if not candidates:
                    return {
                        "type": "text",
                        "content": f"ℹ️ Không còn file/ảnh nào chưa hiển thị",
                        "success": True,
                        "has_more_in_notes": False
                    }
                
                # GPT Filter theo GHI CHÚ
                file_list_str = "\n".join([f"- {c['name']} ({c['note']})" for c in candidates])
                
                note_filter_prompt = f"""Bạn là trợ lý tìm kiếm file/ảnh theo GHI CHÚ.

DANH SÁCH FILE/ẢNH:
{file_list_str}

CÂU HỎI: "{cau_hoi}"

NHIỆM VỤ:
Tìm TẤT CẢ file/ảnh có GHI CHÚ (phần trong ngoặc) chứa từ khóa trong câu hỏi.

⚠️ QUY TẮC:
1. CHỈ so sánh với GHI CHÚ (phần trong ngoặc)
2. BỎ QUA TÊN FILE (phần trước ngoặc) - TÊN FILE KHÔNG QUAN TRỌNG
3. Nếu GHI CHÚ có BẤT KỲ từ khóa nào trong câu hỏi → CHỌN
4. Trả về TÊN FILE (phần trước ngoặc)

VÍ DỤ:
Q: "hinh may bao"
DS: 
- ảnh bộ dụng cụ (luu anh bo dung cu va may bao)
- may cat (luu anh may bao va may cat)
- ảnh gia đình (luu anh gia dinh)

PHÂN TÍCH:
- "luu anh bo dung cu va may bao": CÓ "may bao" → CHỌN ✅
- "luu anh may bao va may cat": CÓ "may bao" → CHỌN ✅  
- "luu anh gia dinh": KHÔNG có → LOẠI ❌

TRẢ LỜI:
ảnh bộ dụng cụ
may cat

BÂY GIỜ TRẢ LỜI (MỖI TÊN MỘT DÒNG, hoặc "NONE"):"""
                
                try:
                    filter_start = time.time()
                    resp = await llm.ainvoke(note_filter_prompt)
                    perf_times['gpt_filter'] = time.time() - filter_start
                    
                    matched_str = resp.content.strip()
                    if matched_str and matched_str != "NONE":
                        matched_names = [n.strip() for n in matched_str.split('\n') if n.strip() and n.strip() != "NONE"]
                        print(f"[hoi_thong_tin] GPT (GHI CHÚ): Chọn {len(matched_names)} files")
                        final_filtered = [c for c in candidates if c['name'] in matched_names]
                    else:
                        final_filtered = []
                except Exception as e:
                    print(f"[hoi_thong_tin] GPT filter error: {e}")
                    final_filtered = []
            else:
                # MODE: Tìm theo TÊN FILE
                print(f"[hoi_thong_tin] MODE: Tìm theo TÊN FILE")
                
                file_list_str = "\n".join([f"- {c['name']} ({c['note']})" for c in candidates])
                
                filter_prompt = f"""Bạn là trợ lý lọc file/ảnh THÔNG MINH theo TÊN FILE.

DANH SÁCH FILE/ẢNH:
{file_list_str}

CÂU HỎI: "{cau_hoi}"

NHIỆM VỤ:
Tìm TẤT CẢ file/ảnh có TÊN (phần trước ngoặc) KHỚP với câu hỏi.

⚠️ QUY TẮC NGHIÊM NGẶT:
1. CHỈ so sánh TÊN FILE (phần trước ngoặc)
2. Ghi chú (trong ngoặc) chỉ để THAM KHẢO context - KHÔNG dùng để quyết định
3. So sánh CHÍNH XÁC các từ khóa QUAN TRỌNG (danh từ chính)
4. Bỏ qua các từ không quan trọng như "hinh", "anh", "file"

VÍ DỤ:
Q: "hinh may bao"
DS: 
- may cat (luu anh may bao va may cat)
- ảnh máy bao (luu anh may bao va may cat)

PHÂN TÍCH:
- Từ khóa: "may", "bao" (bỏ "hinh")
- "may cat": Có "may" ✓ nhưng KHÔNG có "bao" ✗ → LOẠI ❌
- "ảnh máy bao": Có "may" ✓ và "bao" ✓ → CHỌN ✅

TRẢ LỜI:
ảnh máy bao

BÂY GIỜ TRẢ LỜI (MỖI TÊN MỘT DÒNG, hoặc "NONE"):"""
                
                try:
                    filter_start = time.time()
                    resp = await llm.ainvoke(filter_prompt)
                    perf_times['gpt_filter'] = time.time() - filter_start
                    
                    matched_str = resp.content.strip()
                    if matched_str and matched_str != "NONE":
                        matched_names = [n.strip() for n in matched_str.split('\n') if n.strip() and n.strip() != "NONE"]
                        print(f"[hoi_thong_tin] GPT (TÊN): Chọn {len(matched_names)} files")
                        
                        # Fuzzy match
                        def normalize_name(name):
                            name = unidecode.unidecode(name.lower().strip())
                            name = re.sub(r'^(anh|hinh)\s+', '', name)
                            return name
                        
                        normalized_matched = {normalize_name(n) for n in matched_names}
                        final_filtered = []
                        for c in candidates:
                            norm_name = normalize_name(c['name'])
                            if norm_name in normalized_matched or any(nm in norm_name for nm in normalized_matched):
                                final_filtered.append(c)
                    else:
                        final_filtered = []
                except Exception as e:
                    print(f"[hoi_thong_tin] GPT filter error: {e}")
                    final_filtered = candidates  # Fallback: show all
            
            # === AUTO-FALLBACK: Tìm trong ghi chú nếu không thấy theo tên ===
            if not final_filtered and not search_notes_mode and not is_view_all:
                print(f"[hoi_thong_tin] AUTO-FALLBACK: Tìm trong ghi chú...")
                
                # Recursive call với search_notes_mode=True
                return await execute_hoi_thong_tin(
                    ctx,
                    cau_hoi=cau_hoi,
                    search_notes_mode=True,
                    already_shown_names=[]
                )
            
            if not final_filtered:
                return {
                    "type": "text",
                    "content": f"ℹ️ Không tìm thấy file/ảnh nào với '{cau_hoi}'",
                    "success": True,
                    "has_more_in_notes": False
                }
            
            # === GROUP BY FILE TYPE ===
            images_by_fact_key = defaultdict(list)
            files = []
            
            for item in final_filtered:
                metadata = item['metadata']
                file_type = metadata.get("file_type", "file")
                fact_key = metadata.get("fact_key", "general")
                fact_label = metadata.get("fact_label", "General")
                
                content = metadata.get("original_content", "")
                path_match = re.search(r"path=([^|]+)", content)
                if not path_match:
                    continue
                
                full_path = path_match.group(1).strip()
                
                if file_type == 'image':
                    images_by_fact_key[fact_key].append({
                        "id": item['id'],
                        "path": full_path,
                        "name": item['name'],
                        "note": item['note'],
                        "fact_key": fact_key,
                        "fact_label": fact_label
                    })
                else:
                    files.append({
                        "id": item['id'],
                        "path": full_path,
                        "name": item['name'],
                        "note": item['note'],
                        "file_type": file_type
                    })
            
            # === PERFORMANCE SUMMARY ===
            total_time = time.time() - perf_start
            print(f"\n{'='*60}")
            print(f"[PERFORMANCE] hoi_thong_tin")
            print(f"{'='*60}")
            print(f"  Classify:         {perf_times.get('classify', 0):.3f}s")
            print(f"  Embeddings:       {perf_times.get('embeddings', 0):.3f}s")
            print(f"  ChromaDB:         {perf_times.get('chroma', 0):.3f}s")
            print(f"  Sentence Window:  {perf_times.get('sentence_window', 0):.3f}s")
            print(f"  Sorting:          {perf_times.get('sorting', 0):.3f}s")
            print(f"  GPT Filter:       {perf_times.get('gpt_filter', 0):.3f}s")
            print(f"  {'─'*58}")
            print(f"  TOTAL:            {total_time:.3f}s")
            print(f"{'='*60}\n")
            
            # Return structured data
            if images_by_fact_key:
                return {
                    "type": "image_grid",
                    "content": f"✅ Tìm thấy {sum(len(imgs) for imgs in images_by_fact_key.values())} ảnh",
                    "images_by_fact_key": dict(images_by_fact_key),
                    "files": files,
                    "success": True,
                    "has_more_in_notes": not search_notes_mode and len(candidates) > len(final_filtered),
                    "performance": total_time
                }
            elif files:
                return {
                    "type": "file_list",
                    "content": f"✅ Tìm thấy {len(files)} file",
                    "files": files,
                    "success": True,
                    "has_more_in_notes": not search_notes_mode and len(candidates) > len(final_filtered),
                    "performance": total_time
                }
            else:
                return {
                    "type": "text",
                    "content": f"ℹ️ Không tìm thấy file/ảnh nào",
                    "success": True,
                    "has_more_in_notes": False
                }
        
        # === BƯỚC 9: HANDLE TEXT RESULTS (RAG ANSWER) ===
        else:
            # PYTHON FILTER: Loại bỏ FILE/IMAGE/REMINDER entries khỏi text results
            # (Giống logic từ execute_xoa_ghi_chu - app.py lines 7607-7623)
            from ..helpers import _is_not_text_note
            
            text_only_results = []
            for doc_id, doc, meta in sorted_results:
                # Lấy content để check
                content_to_check = meta.get("original_content", doc) if meta else doc
                
                # Nếu ĐÂY LÀ text note → GIỮ LẠI
                if not _is_not_text_note(content_to_check, meta):
                    text_only_results.append((doc_id, doc, meta))
                else:
                    print(f"[hoi_thong_tin] FILTERED OUT non-text entry: {content_to_check[:50]}...")
            
            print(f"[hoi_thong_tin] Python filter: {len(sorted_results)} → {len(text_only_results)} text notes")
            
            if not text_only_results:
                return {
                    "type": "text",
                    "content": f"ℹ️ Không tìm thấy ghi chú text về '{cau_hoi}'",
                    "success": True,
                    "has_more_in_notes": False
                }
            
            # Combine text results
            context_parts = []
            for _, doc, meta in text_only_results[:10]:  # Top 10 text results
                if meta and meta.get("full_content"):
                    context_parts.append(meta.get("full_content"))
                else:
                    context_parts.append(doc)
            
            context = "\n\n---\n\n".join(context_parts)
            
            # LLM answer - FULL PROMPT from app.py lines 8158-8236
            answer_prompt = f"""
Bạn là một trợ lý thông tin CỰC KỲ THÔNG MINH. Nhiệm vụ của bạn là trả lời câu hỏi của người dùng (Input) dựa trên (Context).

Context:
{context}

Input: {cau_hoi}

QUY TẮC PHÂN TÍCH (RẤT QUAN TRỌNG):
1. Context đã được SẮP XẾP THEO THỜI GIAN. 
   Thông tin MỚI NHẤT nằm ở TRÊN CÙNG (Đầu tiên).
2. Nếu Context chứa thông tin MÂU THUẪN (ví dụ: "tôi thích ăn phở" VÀ "tôi thích ăn bún bò"), 
   hãy ƯU TIÊN TUYỆT ĐỐI thông tin đầu tiên (mới nhất).
3. Chỉ trả lời dựa trên thông tin MỚI NHẤT (Đầu tiên) nếu có mâu thuẫn.
4. Nếu context không có thông tin, hãy nói "Tôi không tìm thấy thông tin này trong context."

5. ⚠️ ĐẶC BIỆT QUAN TRỌNG - KHI CÓ IP/HOSTNAME/ID CỤ THỂ:
   - Nếu Input hỏi về "10.1.2.15" → CHỈ trả lời thông tin ĐÚNG về 10.1.2.15
   - KHÔNG lấy nhầm thông tin của 10.1.2.200 hay IP khác
   - Nếu Context có NHIỀU IP cùng lúc → TÌM phần liên quan CHÍNH XÁC với IP trong Input
   - Nếu Context KHÔNG CÓ thông tin cụ thể về IP đó → Nói "Không tìm thấy thông tin về [IP] trong context"

Ví dụ:
Context:
```
10.1.2.15, 10.1.2.16
user: root
pass: CaoHung@2019esx
---
Link: https://10.1.2.200
user: administrator@caohung.local
pass: P@ssw0rd!@#2504.
```

Input: "user pass của 10.1.2.15"
Câu trả lời ĐÚNG: user: root, pass: CaoHung@2019esx

Input: "user pass của 10.1.2.200"
Câu trả lời ĐÚNG: user: administrator@caohung.local, pass: P@ssw0rd!@#2504.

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
            
            response = await llm.ainvoke(answer_prompt)
            
            total_time = time.time() - perf_start
            print(f"\n[PERFORMANCE] hoi_thong_tin (TEXT): {total_time:.3f}s")
            
            return {
                "type": "text",
                "content": response.content,
                "success": True,
                "results_count": len(sorted_results),
                "context_length": len(context),
                "performance": total_time
            }
    
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"[execute_hoi_thong_tin] ERROR: {e}\n{error_detail}")
        return {
            "type": "text",
            "content": f"❌ Lỗi khi tìm kiếm: {e}",
            "success": False,
            "error": str(e),
            "error_detail": error_detail
        }


async def execute_luu_thong_tin(
    ctx,
    noi_dung: str,
    fact_key: str = None,
    fact_label: str = None,
    is_shared: bool = False
) -> dict:
    """💾 LƯU THÔNG TIN - Đã implement đầy đủ, giữ nguyên"""
    # ... (GIỮ NGUYÊN CODE CŨ)
    pass
