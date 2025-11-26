# core_logic/tools/rag_tools.py
# RAG tools: hoi_thong_tin, luu_thong_tin
# UPDATED: 2025-11-21 14:16 - Debug classification

print("[RAG_TOOLS] Module loaded - version 2025-11-21 14:16")

import os
import uuid
import asyncio
from datetime import datetime
import pytz

from ..helpers import (
    call_llm_to_classify,
    get_text_splitter,
    load_user_fact_dict,
    save_user_fact_dict
)

VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")

# ============================================================================
# RAG TOOLS
# ============================================================================

async def execute_hoi_thong_tin(ctx, cau_hoi: str) -> dict:
    """
    📚 HỎI THÔNG TIN - TÌM KIẾM GHI CHÚ (RAG cơ bản)
    
    Logic đơn giản:
    1. Tìm kiếm trong vectorstore với filter user_id
    2. Lấy top-k results (k=10 để đủ context)
    3. Dùng LLM tổng hợp và trả lời
    
    Returns:
        {
            "type": "text",
            "content": "...",
            "success": True/False
        }
    """
    try:
        llm = ctx.llm_logic
        vectorstore = ctx.vectorstore
        user_email = ctx.user_email
        
        print(f"[execute_hoi_thong_tin] Query: '{cau_hoi}' for user: {user_email}")
        
        # Tìm kiếm cả data riêng + data chung (SHARED)
        # Chỉ search trong parent_doc (document chính) như logic gốc
        where_filter = {
            "$and": [
                {
                    "$or": [
                        {"user_id": user_email},
                        {"user_id": "SHARED"}
                    ]
                },
                {"entry_type": "parent_doc"}  # Chỉ lấy parent docs (logic gốc từ appold.py)
            ]
        }
        
        print(f"[execute_hoi_thong_tin] Searching in personal data + shared data...")
        
        # Tăng k=10 để có đủ context
        results = await asyncio.to_thread(
            vectorstore.similarity_search,
            cau_hoi,
            k=10,
            filter=where_filter
        )
        
        print(f"[execute_hoi_thong_tin] Found {len(results)} results")
        
        if not results:
            return {
                "type": "text",
                "content": f"ℹ️ Không tìm thấy thông tin về '{cau_hoi}' trong bộ nhớ của bạn.",
                "success": True
            }
        
        # Debug: In ra documents tìm được
        for i, doc in enumerate(results[:3]):
            print(f"[execute_hoi_thong_tin] Doc {i+1}: {doc.page_content[:100]}...")
        
        # Combine results
        context_parts = []
        for doc in results:
            if hasattr(doc, 'metadata') and doc.metadata:
                full_content = doc.metadata.get('full_content', doc.page_content)
                context_parts.append(full_content)
            else:
                context_parts.append(doc.page_content)
        
        context = "\n\n---\n\n".join(context_parts)
        
        print(f"[execute_hoi_thong_tin] Context length: {len(context)} chars")
        
        # Use LLM to answer
        answer_prompt = f"""Bạn là trợ lý tìm kiếm thông tin.

NHIỆM VỤ: Trả lời câu hỏi của user dựa HOÀN TOÀN trên CONTEXT bên dưới.

⚠️ QUY TẮC BẮT BUỘC:
1. HIỂN THỊ ĐẦY ĐỦ thông tin từ context (username, password, IP, URL, etc.)
2. KHÔNG che giấu, KHÔNG tóm tắt, KHÔNG bỏ qua chi tiết
3. KHÔNG nói "tôi không thể cung cấp" - hãy TRẢ NGAY từ context
4. Nếu context có thông tin → TRẢ NGAY
5. Nếu context KHÔNG có → Nói "Không tìm thấy thông tin về [...]"

CONTEXT (thông tin đã lưu):
{context}

CÂU HỎI: {cau_hoi}

TRẢ LỜI (đầy đủ chi tiết):"""
        
        response = await llm.ainvoke(answer_prompt)
        
        print(f"[execute_hoi_thong_tin] LLM response: {response.content[:200]}...")
        
        return {
            "type": "text",
            "content": response.content,
            "success": True,
            "metadata": {
                "results_count": len(results),
                "context_length": len(context)
            }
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
    """
    💾 LƯU THÔNG TIN vào bộ nhớ với Sentence Window Retrieval.
    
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
        fact_dict = await asyncio.to_thread(load_user_fact_dict, ctx.user_id_str)
        perf_times['load_dict'] = time.time() - step_start
        
        # Auto-classify if not provided
        print(f"[DEBUG] fact_key={fact_key}, fact_label={fact_label}")
        if not fact_key or not fact_label:
            step_start = time.time()
            text_for_classification = original_text
            if len(original_text) > 200:
                text_for_classification = original_text[:200].rsplit(' ', 1)[0] + "..."
            
            print(f"[luu_thong_tin] Gọi GPT classify cho: '{text_for_classification}'")
            fact_key, fact_label, core_query_term = await call_llm_to_classify(
                ctx.llm_logic, text_for_classification, fact_dict
            )
            perf_times['gpt_classify'] = time.time() - step_start
            print(f"[luu_thong_tin] GPT phân loại: Key='{fact_key}', Label='{fact_label}'")
        else:
            print(f"[luu_thong_tin] SKIP classify (đã có fact_key='{fact_key}')")
            core_query_term = None
            perf_times['gpt_classify'] = 0
        
        # Prepare metadata
        step_start = time.time()
        current_timestamp_iso = datetime.now(VN_TZ).isoformat()
        parent_id = f"parent_{ctx.user_id_str}_{uuid.uuid4().hex[:8]}"
        
        parent_metadata = {
            "user_id": "SHARED" if is_shared else ctx.user_email,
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
                "user_id": "SHARED" if is_shared else ctx.user_email,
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
            ctx.vectorstore.add_texts,
            texts=chunks_to_save,
            metadatas=metadatas_to_save
        )
        perf_times['chroma_add'] = time.time() - step_start
        
        # Update fact cache
        step_start = time.time()
        if core_query_term and core_query_term.strip().lower() != "all":
            cache_key = core_query_term.strip().lower()
            fact_dict[cache_key] = {"key": fact_key, "label": fact_label}
            await asyncio.to_thread(save_user_fact_dict, ctx.user_id_str, fact_dict)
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
