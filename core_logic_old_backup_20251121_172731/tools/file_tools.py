"""
File Management Tools
- execute_tim_kiem_file: Tìm kiếm file theo tên
- execute_xoa_file: Xóa file
- execute_luu_file: Lưu/upload file mới
"""

import asyncio
import os
import mimetypes
from typing import Optional


async def execute_tim_kiem_file(ctx, tu_khoa: str) -> dict:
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
        # Import file_manager
        import file_manager
        
        # B1. TÌM bằng file_manager.search_files_by_name
        candidates = await asyncio.to_thread(
            file_manager.search_files_by_name,
            vectorstore=ctx.vectorstore,
            embeddings=ctx.embeddings,
            llm=ctx.llm_logic,
            name_query=tu_khoa,
            user_id=ctx.user_email,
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

            resp = await ctx.llm_logic.ainvoke(filter_prompt)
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


async def execute_xoa_file(ctx, tu_khoa: str) -> dict:
    """
    🗑️ XÓA FILE/ẢNH đã lưu theo tên.
    
    ✅ DÙNG KHI user muốn XÓA file cụ thể:
    - "xóa file báo cáo 2024"
    - "xóa ảnh du lịch"
    - "delete file ds 2022"
    
    Tìm file theo tên, sau đó xóa cả metadata và file vật lý.
    """
    try:
        import file_manager
        
        # B1. TÌM file bằng search_files_by_name
        print(f"[xoa_file] Tìm file: '{tu_khoa}'")
        candidates = await asyncio.to_thread(
            file_manager.search_files_by_name,
            vectorstore=ctx.vectorstore,
            embeddings=ctx.embeddings,
            llm=ctx.llm_logic,
            name_query=tu_khoa,
            user_id=ctx.user_email,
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

            resp = await ctx.llm_logic.ainvoke(filter_prompt)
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
            vectorstore=ctx.vectorstore,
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
    ctx,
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
        import file_manager
        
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

            resp = await ctx.llm_logic.ainvoke(classify_prompt)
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
            vectorstore=ctx.vectorstore,
            embeddings=ctx.embeddings,
            src_path=file_path,
            original_name=original_name,
            user_note=user_note,
            user_id=ctx.user_email,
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
