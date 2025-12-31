"""
note_api.py
Backend API endpoints cho Notes với Attachments
Tích hợp vào api_server.py

Chứa:
- POST /api/notes/create-with-files (multipart upload)
- GET /api/notes/list
- POST /api/notes/search
- GET /api/notes/files/<note_id>/<filename>
- DELETE /api/notes/<note_id>
"""

import os
import uuid
import shutil
import traceback
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path

from fastapi import APIRouter, File, UploadFile, Form, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import pytz

# =========================================================
# CONFIGURATION
# =========================================================

# Base directory cho uploads
UPLOADS_BASE_DIR = Path("/home/itcaohung/AI NEW/uploads/notes")
UPLOADS_BASE_DIR.mkdir(parents=True, exist_ok=True)

# Giới hạn
MAX_FILES_PER_NOTE = 5
MAX_FILE_SIZE_MB = 10
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

# Allowed file types
ALLOWED_IMAGE_TYPES = ["image/png", "image/jpeg", "image/jpg", "image/gif", "image/webp"]
ALLOWED_DOC_TYPES = ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]
ALLOWED_TYPES = ALLOWED_IMAGE_TYPES + ALLOWED_DOC_TYPES

# Timezone
VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")

# =========================================================
# PYDANTIC MODELS
# =========================================================

class Attachment(BaseModel):
    type: str = Field(..., description="Loại file: 'image' hoặc 'document'")
    filename: str = Field(..., description="Tên file đã lưu")
    original_name: str = Field(..., description="Tên file gốc từ user")
    mime_type: str = Field(..., description="MIME type")
    size_bytes: int = Field(..., description="Kích thước file (bytes)")
    url: str = Field(..., description="URL để truy cập file")
    thumbnail_url: Optional[str] = Field(None, description="URL thumbnail (nếu là ảnh)")
    width: Optional[int] = None
    height: Optional[int] = None


class NoteWithAttachments(BaseModel):
    id: str
    content: str
    fact_key: str = "general"
    fact_label: str = "General"
    timestamp: str
    user_id: str
    attachments: List[Attachment] = []
    has_attachments: bool = False
    attachment_count: int = 0


class NoteCreateResponse(BaseModel):
    success: bool
    note_id: Optional[str] = None
    fact_key: str = "general"
    fact_label: str = "General"
    attachments: List[Attachment] = []
    message: str


class NoteListResponse(BaseModel):
    success: bool
    notes: List[NoteWithAttachments] = []
    total: int = 0
    has_more: bool = False
    message: str = ""


class NoteSearchRequest(BaseModel):
    query: str = Field(..., description="Từ khóa tìm kiếm")
    user_email: str = Field(..., description="Email user")
    max_results: int = Field(default=20, description="Số kết quả tối đa")
    include_attachments: bool = Field(default=True)


class NoteSearchResponse(BaseModel):
    success: bool
    results: List[NoteWithAttachments] = []
    query: str
    total_found: int = 0
    message: str = ""


class NoteDeleteRequest(BaseModel):
    user_email: str = Field(..., description="Email user (để xác thực quyền)")


class NoteDeleteResponse(BaseModel):
    success: bool
    message: str
    files_deleted: int = 0


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def generate_note_id() -> str:
    """Tạo unique note ID"""
    return f"note_{uuid.uuid4().hex[:12]}"


def sanitize_filename(filename: str) -> str:
    """Làm sạch tên file để an toàn lưu trữ"""
    # Giữ lại chỉ alphanumeric, dots, underscores, hyphens
    import re
    name, ext = os.path.splitext(filename)
    safe_name = re.sub(r'[^\w\-.]', '_', name)
    return f"{safe_name}{ext}"


def get_file_type(mime_type: str) -> str:
    """Xác định loại file từ MIME type"""
    if mime_type in ALLOWED_IMAGE_TYPES:
        return "image"
    return "document"


def create_thumbnail(input_path: Path, output_path: Path, size: int = 200) -> bool:
    """
    Tạo thumbnail cho ảnh
    
    Args:
        input_path: Đường dẫn file gốc
        output_path: Đường dẫn thumbnail
        size: Kích thước max (width/height)
    
    Returns:
        bool: True nếu thành công
    """
    try:
        from PIL import Image
        
        with Image.open(input_path) as img:
            # Convert RGBA to RGB nếu cần (cho JPEG)
            if img.mode in ('RGBA', 'P') and output_path.suffix.lower() in ['.jpg', '.jpeg']:
                img = img.convert('RGB')
            
            # Tạo thumbnail
            img.thumbnail((size, size), Image.Resampling.LANCZOS)
            
            # Lưu với quality tốt
            if output_path.suffix.lower() in ['.jpg', '.jpeg']:
                img.save(output_path, quality=85, optimize=True)
            else:
                img.save(output_path, optimize=True)
        
        return True
    except Exception as e:
        print(f"❌ Lỗi tạo thumbnail: {e}")
        return False


def get_image_dimensions(file_path: Path) -> tuple:
    """Lấy kích thước ảnh (width, height)"""
    try:
        from PIL import Image
        with Image.open(file_path) as img:
            return img.size
    except:
        return (None, None)


async def save_uploaded_file(
    file: UploadFile,
    note_id: str
) -> Optional[Attachment]:
    """
    Lưu file upload và tạo thumbnail nếu là ảnh
    
    Returns:
        Attachment object hoặc None nếu lỗi
    """
    try:
        # Validate MIME type
        content_type = file.content_type or "application/octet-stream"
        if content_type not in ALLOWED_TYPES:
            print(f"⚠️ File type không hợp lệ: {content_type}")
            return None
        
        # Đọc nội dung file
        contents = await file.read()
        
        # Validate size
        if len(contents) > MAX_FILE_SIZE_BYTES:
            print(f"⚠️ File quá lớn: {len(contents)} bytes")
            return None
        
        # Tạo thư mục cho note
        note_dir = UPLOADS_BASE_DIR / note_id
        note_dir.mkdir(parents=True, exist_ok=True)
        
        # Sanitize filename
        original_name = file.filename or "unnamed"
        safe_filename = sanitize_filename(original_name)
        
        # Đảm bảo unique filename
        file_path = note_dir / safe_filename
        counter = 1
        while file_path.exists():
            name, ext = os.path.splitext(safe_filename)
            safe_filename = f"{name}_{counter}{ext}"
            file_path = note_dir / safe_filename
            counter += 1
        
        # Lưu file
        with open(file_path, "wb") as f:
            f.write(contents)
        
        # Tạo Attachment object
        file_type = get_file_type(content_type)
        attachment = Attachment(
            type=file_type,
            filename=safe_filename,
            original_name=original_name,
            mime_type=content_type,
            size_bytes=len(contents),
            url=f"/api/notes/files/{note_id}/{safe_filename}"
        )
        
        # Tạo thumbnail nếu là ảnh
        if file_type == "image":
            thumb_filename = f"thumb_{safe_filename}"
            thumb_path = note_dir / thumb_filename
            
            if create_thumbnail(file_path, thumb_path):
                attachment.thumbnail_url = f"/api/notes/files/{note_id}/{thumb_filename}"
            
            # Lấy dimensions
            width, height = get_image_dimensions(file_path)
            attachment.width = width
            attachment.height = height
        
        return attachment
        
    except Exception as e:
        print(f"❌ Lỗi save_uploaded_file: {e}")
        traceback.print_exc()
        return None


def delete_note_files(note_id: str) -> int:
    """
    Xóa tất cả files của một note
    
    Returns:
        Số files đã xóa
    """
    try:
        note_dir = UPLOADS_BASE_DIR / note_id
        if note_dir.exists():
            files = list(note_dir.iterdir())
            count = len(files)
            shutil.rmtree(note_dir)
            return count
        return 0
    except Exception as e:
        print(f"❌ Lỗi delete_note_files: {e}")
        return 0


# =========================================================
# API ROUTER
# =========================================================

router = APIRouter(prefix="/api/notes", tags=["Notes"])


@router.post("/create-with-files", response_model=NoteCreateResponse)
async def create_note_with_files(
    content: str = Form(..., description="Nội dung ghi chú"),
    user_email: str = Form(..., description="Email người tạo"),
    auto_classify: bool = Form(default=True, description="Tự động phân loại"),
    is_shared: bool = Form(default=False, description="Chia sẻ cho tất cả"),
    files: List[UploadFile] = File(default=[], description="Files đính kèm")
):
    """
    Tạo ghi chú mới với files đính kèm
    
    - Hỗ trợ multipart/form-data
    - Tự động tạo thumbnail cho ảnh
    - Tự động phân loại nội dung (nếu auto_classify=True)
    """
    try:
        print(f"📝 [Notes API] Tạo ghi chú từ: {user_email}")
        print(f"📝 [Notes API] Nội dung: {content[:100]}...")
        print(f"📝 [Notes API] Số files: {len(files)}")
        
        # Validate số files
        if len(files) > MAX_FILES_PER_NOTE:
            return NoteCreateResponse(
                success=False,
                message=f"❌ Tối đa {MAX_FILES_PER_NOTE} files mỗi ghi chú"
            )
        
        # Tạo note ID
        note_id = generate_note_id()
        
        # Xử lý files
        attachments: List[Attachment] = []
        for file in files:
            if file.filename:  # Bỏ qua empty files
                attachment = await save_uploaded_file(file, note_id)
                if attachment:
                    attachments.append(attachment)
        
        # Phân loại nội dung
        fact_key = "general"
        fact_label = "General"
        
        if auto_classify:
            try:
                # Import từ api_server
                import sys
                if 'core_logic' in sys.modules:
                    core_logic = sys.modules['core_logic']
                else:
                    import core_logic
                
                if 'api_server' in sys.modules:
                    api_server = sys.modules['api_server']
                    llm = api_server.llm_logic
                    
                    from data_layer_postgres import load_fact_map
                    fact_map = load_fact_map(user_email) if not is_shared else {}
                    
                    fact_key, fact_label, _ = await core_logic.call_llm_to_classify(
                        llm=llm,
                        question=content,
                        fact_map=fact_map
                    )
                    print(f"📝 [Notes API] Phân loại: {fact_key} ({fact_label})")
            except Exception as e:
                print(f"⚠️ [Notes API] Không thể phân loại: {e}")
        
        # Lưu vào vectorstore
        try:
            import sys
            if 'api_server' in sys.modules:
                api_server = sys.modules['api_server']
                vectorstore = await api_server.initialize_vectorstore()
                
                # Chuẩn bị metadata
                timestamp_str = datetime.now(VN_TZ).isoformat()
                
                # Text để embed
                vector_text = f"{fact_label} | {content}"
                
                # Metadata với attachments
                metadata = {
                    "fact_key": fact_key,
                    "fact_label": fact_label,
                    "entry_type": "note",
                    "timestamp": timestamp_str,
                    "original_content": content,
                    "is_shared": is_shared,
                    "user_id": "SHARED" if is_shared else user_email,
                    "note_id": note_id,  # Quan trọng: để liên kết với files
                    "has_attachments": len(attachments) > 0,
                    "attachment_count": len(attachments),
                    "attachments": [att.model_dump() for att in attachments]
                }
                
                # Thêm vào vectorstore
                result = vectorstore.add_texts(
                    texts=[vector_text],
                    metadatas=[metadata],
                    ids=[note_id]
                )
                
                print(f"✅ [Notes API] Đã lưu ghi chú: {note_id}")
                
                return NoteCreateResponse(
                    success=True,
                    note_id=note_id,
                    fact_key=fact_key,
                    fact_label=fact_label,
                    attachments=attachments,
                    message=f"✅ Đã lưu ghi chú" + (f" với {len(attachments)} file đính kèm" if attachments else "")
                )
            else:
                raise Exception("api_server module not loaded")
                
        except Exception as e:
            # Rollback: xóa files đã upload
            delete_note_files(note_id)
            raise e
            
    except Exception as e:
        print(f"❌ [Notes API] Lỗi tạo ghi chú: {e}")
        traceback.print_exc()
        return NoteCreateResponse(
            success=False,
            message=f"❌ Lỗi: {str(e)}"
        )


@router.get("/list", response_model=NoteListResponse)
async def list_notes(
    user_email: str = Query(..., description="Email user"),
    limit: int = Query(default=50, le=100, description="Số lượng tối đa"),
    offset: int = Query(default=0, description="Offset cho pagination"),
    include_attachments: bool = Query(default=True, description="Bao gồm thông tin attachments")
):
    """
    Lấy danh sách ghi chú của user
    """
    try:
        print(f"📋 [Notes API] List notes cho: {user_email}")
        
        import sys
        if 'api_server' not in sys.modules:
            return NoteListResponse(
                success=False,
                message="API server not ready"
            )
        
        api_server = sys.modules['api_server']
        
        # Query trực tiếp từ PostgreSQL thay vì vectorstore
        # Sử dụng connection string từ api_server
        from postgres_utils import get_postgres_connection_string
        import psycopg2
        import json as json_module
        
        conn_string = get_postgres_connection_string()
        conn = psycopg2.connect(conn_string)
        cursor = conn.cursor()
        
        # Query notes với entry_type='note' và user_id match
        cursor.execute("""
            SELECT id, document, cmetadata 
            FROM langchain_pg_embedding 
            WHERE cmetadata->>'entry_type' = 'note' 
              AND cmetadata->>'user_id' = %s
            ORDER BY cmetadata->>'timestamp' DESC
            LIMIT %s OFFSET %s
        """, (user_email, limit, offset))
        
        rows = cursor.fetchall()
        
        # Count total
        cursor.execute("""
            SELECT COUNT(*) 
            FROM langchain_pg_embedding 
            WHERE cmetadata->>'entry_type' = 'note' 
              AND cmetadata->>'user_id' = %s
        """, (user_email,))
        total = cursor.fetchone()[0]
        
        cursor.close()
        conn.close()
        
        # Convert to response format
        notes_response = []
        for row in rows:
            doc_id, content, metadata_json = row
            
            # Parse metadata
            if isinstance(metadata_json, str):
                metadata = json_module.loads(metadata_json)
            else:
                metadata = metadata_json or {}
            
            # Get display content
            display_content = metadata.get('original_content') or content
            
            attachments = []
            if include_attachments and metadata.get('attachments'):
                for att_data in metadata['attachments']:
                    attachments.append(Attachment(**att_data))
            
            notes_response.append(NoteWithAttachments(
                id=metadata.get('note_id') or str(doc_id),
                content=display_content,
                fact_key=metadata.get('fact_key', 'general'),
                fact_label=metadata.get('fact_label', 'General'),
                timestamp=metadata.get('timestamp', ''),
                user_id=metadata.get('user_id', ''),
                attachments=attachments,
                has_attachments=metadata.get('has_attachments', False),
                attachment_count=metadata.get('attachment_count', 0)
            ))
        
        return NoteListResponse(
            success=True,
            notes=notes_response,
            total=total,
            has_more=total > offset + limit,
            message=f"Tìm thấy {total} ghi chú"
        )
        
    except Exception as e:
        print(f"❌ [Notes API] Lỗi list notes: {e}")
        traceback.print_exc()
        return NoteListResponse(
            success=False,
            message=f"Lỗi: {str(e)}"
        )


@router.post("/search", response_model=NoteSearchResponse)
async def search_notes(request: NoteSearchRequest):
    """
    Tìm kiếm ghi chú theo nội dung (semantic search)
    """
    try:
        print(f"🔍 [Notes API] Search: '{request.query}' cho {request.user_email}")
        
        import sys
        if 'api_server' not in sys.modules:
            return NoteSearchResponse(
                success=False,
                query=request.query,
                message="API server not ready"
            )
        
        api_server = sys.modules['api_server']
        vectorstore = await api_server.initialize_vectorstore()
        llm = api_server.llm_logic
        embeddings = api_server.embeddings
        
        # Import note_manager
        import note_manager
        
        # Thực hiện search
        results = note_manager.find_notes_by_content(
            vectorstore=vectorstore,
            embeddings=embeddings,
            llm=llm,
            content_query=request.query,
            max_results=request.max_results
        )
        
        # Filter theo user
        user_results = [
            r for r in results
            if r.get('metadata', {}).get('user_id') == request.user_email
        ]
        
        # Convert to response format
        notes_response = []
        for note in user_results:
            metadata = note.get('metadata', {})
            
            attachments = []
            if request.include_attachments and metadata.get('attachments'):
                for att_data in metadata['attachments']:
                    attachments.append(Attachment(**att_data))
            
            notes_response.append(NoteWithAttachments(
                id=note.get('id', ''),
                content=note.get('content', ''),
                fact_key=metadata.get('fact_key', 'general'),
                fact_label=metadata.get('fact_label', 'General'),
                timestamp=metadata.get('timestamp', ''),
                user_id=metadata.get('user_id', ''),
                attachments=attachments,
                has_attachments=metadata.get('has_attachments', False),
                attachment_count=metadata.get('attachment_count', 0)
            ))
        
        return NoteSearchResponse(
            success=True,
            results=notes_response,
            query=request.query,
            total_found=len(notes_response),
            message=f"Tìm thấy {len(notes_response)} kết quả"
        )
        
    except Exception as e:
        print(f"❌ [Notes API] Lỗi search: {e}")
        traceback.print_exc()
        return NoteSearchResponse(
            success=False,
            query=request.query,
            message=f"Lỗi: {str(e)}"
        )


@router.get("/files/{note_id}/{filename}")
async def serve_note_file(note_id: str, filename: str):
    """
    Serve file đính kèm của ghi chú
    """
    try:
        # Validate path để tránh path traversal
        if ".." in note_id or ".." in filename:
            raise HTTPException(status_code=400, detail="Invalid path")
        
        file_path = UPLOADS_BASE_DIR / note_id / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        
        # Detect MIME type
        import mimetypes
        mime_type, _ = mimetypes.guess_type(str(file_path))
        
        return FileResponse(
            path=file_path,
            media_type=mime_type or "application/octet-stream",
            headers={
                "Cache-Control": "public, max-age=86400"  # Cache 1 ngày
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ [Notes API] Lỗi serve file: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{note_id}", response_model=NoteDeleteResponse)
async def delete_note(note_id: str, request: NoteDeleteRequest):
    """
    Xóa ghi chú và tất cả files đính kèm
    """
    try:
        print(f"🗑️ [Notes API] Xóa note: {note_id} bởi {request.user_email}")
        
        import sys
        if 'api_server' not in sys.modules:
            return NoteDeleteResponse(
                success=False,
                message="API server not ready"
            )
        
        api_server = sys.modules['api_server']
        vectorstore = await api_server.initialize_vectorstore()
        
        # Import note_manager
        import note_manager
        
        # Kiểm tra quyền sở hữu (TODO: implement proper check)
        # Hiện tại chỉ xóa luôn
        
        # Xóa khỏi vectorstore
        success = note_manager.delete_note_by_id(vectorstore, note_id)
        
        if success:
            # Xóa files
            files_deleted = delete_note_files(note_id)
            
            return NoteDeleteResponse(
                success=True,
                message=f"✅ Đã xóa ghi chú" + (f" và {files_deleted} file" if files_deleted > 0 else ""),
                files_deleted=files_deleted
            )
        else:
            return NoteDeleteResponse(
                success=False,
                message="❌ Không thể xóa ghi chú"
            )
            
    except Exception as e:
        print(f"❌ [Notes API] Lỗi xóa note: {e}")
        traceback.print_exc()
        return NoteDeleteResponse(
            success=False,
            message=f"Lỗi: {str(e)}"
        )


# =========================================================
# INTEGRATION HELPER
# =========================================================

def register_note_routes(app):
    """
    Đăng ký routes vào FastAPI app
    
    Gọi trong api_server.py:
        from note_api import register_note_routes
        register_note_routes(app)
    """
    app.include_router(router)
    print("✅ [Notes API] Đã đăng ký routes")
