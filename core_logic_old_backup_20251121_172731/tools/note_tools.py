"""
Note Management Tools
- execute_xem_ghi_chu: Xem danh sách ghi chú
- execute_tao_ghi_chu: Tạo ghi chú mới
- execute_xoa_ghi_chu: Xóa ghi chú
"""

import asyncio
from datetime import datetime
from typing import Optional
import pytz

# Import helpers
from core_logic.helpers import (
    call_llm_to_classify,
    _vectorstore_query,
    _vectorstore_delete,
    _is_not_text_note,
    _llm_filter_for_deletion
)

VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")


async def execute_xem_ghi_chu(
    ctx,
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
        import note_manager
        
        # Lấy tất cả notes từ note_manager
        print(f"[xem_ghi_chu] Fetching notes for user: {ctx.user_email}, limit={limit}")
        
        notes = await asyncio.to_thread(
            note_manager.list_all_notes,
            vectorstore=ctx.vectorstore,
            limit=limit
        )
        
        # Filter theo user (bao gồm data chung nếu include_shared=True)
        if include_shared:
            user_notes = [
                note for note in notes
                if note.get("metadata", {}).get("user_id") in [ctx.user_email, "SHARED"]
            ]
        else:
            user_notes = [
                note for note in notes
                if note.get("metadata", {}).get("user_id") == ctx.user_email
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
    ctx,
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
        is_shared: True = data chung, False = data riêng
    
    Returns:
        {
            "type": "text",
            "content": "✅ Đã lưu ghi chú",
            "success": True,
            "note_id": "..."
        }
    """
    try:
        import note_manager
        
        # Auto-classify fact_key/fact_label nếu rỗng
        if not fact_key or not fact_label:
            print(f"[tao_ghi_chu] Auto-classifying fact_key/label for: {content[:50]}...")
            classified_key, classified_label, _ = await call_llm_to_classify(
                llm=ctx.llm_logic,
                question=content,
                fact_map=ctx.fact_dict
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
            vectorstore=ctx.vectorstore,
            content=content,
            user_id="SHARED" if is_shared else ctx.user_email,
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
    ctx,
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
        # === BƯỚC 1: VECTOR SEARCH (Tìm gần giống) ===
        # Copy từ app.py _delete_note_by_content_db (lines 1590-1660)
        query_vector = ctx.embeddings.embed_query(note_query)
        results = await asyncio.to_thread(
            _vectorstore_query,
            ctx.vectorstore,
            query_embeddings=[query_vector],
            n_results=20,  # Lấy 20 ứng viên
            include=["documents", "metadatas"]
        )
        
        ids_to_process = results.get("ids", [[]])[0]
        docs_to_process = results.get("documents", [[]])[0]
        metadatas_to_process = results.get("metadatas", [[]])[0] if "metadatas" in results else [{}] * len(ids_to_process)
        
        if not ids_to_process:
            return {
                "type": "text",
                "content": f"ℹ️ Không tìm thấy ghi chú nào khớp với '{note_query}'",
                "success": True,
                "deleted_count": 0
            }
        
        print(f"[xoa_ghi_chu] B1: Vector search tìm thấy {len(ids_to_process)} ứng viên")
        
        # === BƯỚC 2: PYTHON FILTER (Lọc bỏ rác) ===
        # Lọc bỏ FILE, IMAGE, REMINDER để LLM không bị nhiễu
        candidate_notes = []
        for doc_id, content, metadata in zip(ids_to_process, docs_to_process, metadatas_to_process):
            if not content:
                continue
            
            # Chỉ lấy ghi chú của user này (và bỏ qua SHARED nếu cần)
            if metadata and metadata.get("user_id") != ctx.user_email:
                continue
            
            # Bỏ qua các loại không phải text note
            if _is_not_text_note(content, metadata):
                continue
            
            # Đây là ghi chú văn bản thuần túy -> thêm vào danh sách ứng viên
            candidate_notes.append({"id": doc_id, "doc": content, "metadata": metadata})
        
        if not candidate_notes:
            return {
                "type": "text",
                "content": f"ℹ️ Không tìm thấy ghi chú văn bản nào khớp với '{note_query}'",
                "success": True,
                "deleted_count": 0
            }
        
        print(f"[xoa_ghi_chu] B2: Python filter còn lại {len(candidate_notes)} ghi chú văn bản")
        
        # === BƯỚC 3: LLM FILTER (Lọc thông minh) ===
        # Gọi LLM để lọc chính xác (sync call)
        filtered_results = await asyncio.to_thread(
            _llm_filter_for_deletion,
            ctx.llm_logic,
            note_query,
            candidate_notes
        )
        
        if not filtered_results:
            return {
                "type": "text",
                "content": f"ℹ️ Không tìm thấy ghi chú chính xác với '{note_query}' (LLM lọc hết)",
                "success": True,
                "deleted_count": 0
            }
        
        print(f"[xoa_ghi_chu] B3: LLM filter chọn {len(filtered_results)} ghi chú để xóa")
        
        # === BƯỚC 4: XÓA GHI CHÚ ===
        # Xóa tất cả ghi chú đã lọc
        ids_to_delete = [r['id'] for r in filtered_results]
        
        await asyncio.to_thread(
            _vectorstore_delete,
            ctx.vectorstore,
            ids=ids_to_delete
        )
        
        deleted_count = len(ids_to_delete)
        print(f"[xoa_ghi_chu] Đã xóa {deleted_count} ghi chú: '{note_query}'")
        
        # Build response message
        deleted_previews = [r['doc'][:100] + "..." for r in filtered_results[:3]]
        msg = f"✅ Đã xóa {deleted_count} ghi chú:\n\n"
        for i, preview in enumerate(deleted_previews, 1):
            msg += f"{i}. {preview}\n"
        
        if deleted_count > 3:
            msg += f"\n...và {deleted_count - 3} ghi chú khác"
        
        return {
            "type": "text",
            "content": msg,
            "success": True,
            "deleted_count": deleted_count,
            "deleted_note_ids": ids_to_delete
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
