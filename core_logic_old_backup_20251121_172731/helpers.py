# core_logic/helpers.py
# Helper functions cho core logic

import os
import re
import json
import hashlib
import time
from typing import Optional, Tuple, Dict
from datetime import datetime, timedelta
import pytz

try:
    import unidecode
except ImportError:
    class unidecode:
        @staticmethod
        def unidecode(text):
            return text

from langchain_openai import ChatOpenAI
from langchain.text_splitter import RecursiveCharacterTextSplitter

# ============================================================================
# CONSTANTS
# ============================================================================

VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")
_CLASSIFY_CACHE = {}
_CLASSIFY_CACHE_TIMEOUT = 300  # 5 phút

# ============================================================================
# FACT DICTIONARY HELPERS
# ============================================================================

def get_user_fact_dict_path(user_id_str: str) -> str:
    """Lấy đường dẫn file fact_map.json của user"""
    return os.path.join("user_data", "fact_dictionaries", user_id_str, "fact_map.json")

def load_user_fact_dict(user_id_str: str) -> dict:
    """Tải từ điển fact của user từ file JSON"""
    path = get_user_fact_dict_path(user_id_str)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Lỗi đọc fact dict {user_id_str}: {e}")
    return {}

def save_user_fact_dict(user_id_str: str, data: dict):
    """Lưu từ điển fact của user vào file JSON"""
    path = get_user_fact_dict_path(user_id_str)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"⚠️ Lỗi lưu fact dict {user_id_str}: {e}")

# ============================================================================
# RAG HELPERS
# ============================================================================

def build_rag_filter_from_query(query: str) -> Optional[dict]:
    """
    Phát hiện loại file từ query và trả về filter metadata.
    Copy từ app.py lines 5954-6047
    """
    q_low = unidecode.unidecode(query.lower())
    
    # Case 1: "Tất cả" + "trong" → Không filter (lấy cả text + file)
    is_all_request = bool(re.search(r'\b(tat ca|tất cả|all|ds|danh sach)\b', q_low))
    has_in_category = bool(re.search(r'\b(trong|vao|o|tai|of|in)\b', q_low))
    if is_all_request and has_in_category:
        return None
    
    # Case 2: "Tất cả" (không "trong") hoặc "file + ảnh" → file_master
    has_both = (
        bool(re.search(r'\b(file|tai lieu|tài liệu)\b', q_low)) and 
        bool(re.search(r'\b(anh|hinh|image)\b', q_low))
    )
    if is_all_request or has_both:
        return {"entry_type": "file_master"}
    
    # Case 3: Loại file cụ thể (word, excel, pdf)
    has_list_context = bool(re.search(r'\b(ds|danh sach|xem|tat ca|tất cả|list)\b', q_low))
    if has_list_context:
        if re.search(r'\b(word|docx?|van ban|văn bản)\b', q_low):
            return {"$and": [{"file_type": "word"}, {"entry_type": "file_master"}]}
        if re.search(r'\b(excel|xlsx?|xls|trang tinh|trang tính)\b', q_low):
            return {"$and": [{"file_type": "excel"}, {"entry_type": "file_master"}]}
        if re.search(r'\bpdf\b', q_low):
            return {"$and": [{"file_type": "pdf"}, {"entry_type": "file_master"}]}
    
    # Case 4: Ảnh
    if re.search(r"\b(anh|hinh|images?|imgs?)\b", q_low):
        return {"$and": [{"file_type": "image"}, {"entry_type": "file_master"}]}
    
    # Case 5: File chung
    file_keywords = ["file", "tai lieu", "tài liệu", "document"]
    if any(re.search(r"\b" + re.escape(kw) + r"\b", q_low) for kw in file_keywords):
        return {"entry_type": "file_master"}
    
    return None

def helper_sort_results_by_timestamp(
    ids: list, 
    docs: list, 
    metadatas: list
) -> list:
    """
    Sắp xếp kết quả Chroma theo 'timestamp' (mới nhất lên đầu).
    Copy từ appold.py lines 5525-5565
    """
    temp_results_list = []
    
    # 1. Gộp 3 list lại
    for doc_id, content, metadata in zip(ids, docs, metadatas):
        ts_str = "1970-01-01T00:00:00+00:00" # Mốc Unix (cho data cũ)
        
        if metadata and metadata.get("timestamp"):
            ts_str = metadata.get("timestamp")
        
        temp_results_list.append({
            "id": doc_id, 
            "content": content, 
            "metadata": metadata, 
            "timestamp_str": ts_str
        })
    
    # 2. Sắp xếp (mới nhất -> cũ nhất)
    try:
        sorted_temp_list = sorted(
            temp_results_list, 
            key=lambda x: x["timestamp_str"], 
            reverse=True
        )
    except Exception as e_sort:
        print(f"⚠️ Lỗi khi sắp xếp timestamp: {e_sort}. Dùng danh sách gốc.")
        sorted_temp_list = temp_results_list

    # 3. Trả về dạng list of tuples
    return [
        (item["id"], item["content"], item["metadata"]) 
        for item in sorted_temp_list
    ]

async def call_llm_to_classify(
    llm: ChatOpenAI, 
    question: str, 
    fact_map: dict
) -> Tuple[str, str, str]:
    """
    Phân loại query thành (fact_key, fact_label, core_query_term).
    Có cache để tránh gọi GPT nhiều lần (V105).
    Copy từ app.py lines 2576-2720
    """
    global _CLASSIFY_CACHE
    
    # Cache check
    cache_key = hashlib.md5(question.lower().strip().encode()).hexdigest()
    now = time.time()
    
    if cache_key in _CLASSIFY_CACHE:
        cached_data, cached_time = _CLASSIFY_CACHE[cache_key]
        if (now - cached_time) < _CLASSIFY_CACHE_TIMEOUT:
            fact_key, fact_label, core_query = cached_data
            print(f"[call_llm_to_classify] ⚡ CACHE HIT! -> '{fact_key}'")
            return fact_key, fact_label, core_query
    
    # Build context từ fact_map
    existing_facts_str = "Context (Fact) hiện tại:\n(Không có)"
    try:
        if fact_map and isinstance(fact_map, dict):
            existing_facts_list = []
            seen_keys = set()
            for data in fact_map.values():
                if isinstance(data, dict):
                    key = data.get("key")
                    label = data.get("label")
                    if key and key not in seen_keys:
                        existing_facts_list.append(f"- Key: {key} (Label: {label})")
                        seen_keys.add(key)
                elif isinstance(data, str) and data not in seen_keys:
                    label = data.replace("_", " ").title()
                    existing_facts_list.append(f"- Key: {data} (Label: {label})")
                    seen_keys.add(data)
            if existing_facts_list:
                existing_facts_str = "Context (Fact) hiện tại:\n" + "\n".join(sorted(existing_facts_list))
    except Exception as e:
        print(f"⚠️ Lỗi parse fact_map: {e}")
    
    # Prompt - COPY FROM appold.py lines 2034-2100
    prompt_text = f"""
    Bạn là một chuyên gia Phân tích Query (Classifier).
    
    Query: "{question}"

    {existing_facts_str}

    NHIỆM VỤ:
    1. Đọc kỹ Query và phân tích CHỦ ĐỀ CHÍNH (không chỉ từ khóa).
    2. So sánh CHỦ ĐỀ của Query với Context (Fact) hiện tại.
    3. ƯU TIÊN 1 (Tái sử dụng): Nếu CHỦ ĐỀ của Query GIỐNG với một Fact đã có, TÁI SỬ DỤNG fact_key đó.
    4. ƯU TIÊN 2 (Tạo mới): Nếu CHỦ ĐỀ KHÁC HOÀN TOÀN, TẠO MỚI fact_key phù hợp.
    5. Xác định 'core_query_term':
       - ⚠️ CÂU HỎI TỔNG HỢP (Trả về "ALL"):
         * Có từ: "gì?", "tất cả", "danh sách", "ds", "xem trong", "cho tôi"
         * Ví dụ: "tôi thích ăn gì?", "danh sách IP công ty", "xem tất cả server"
       - CÂU CỤ THỂ (Trả về từ khóa):
         * Tìm 1 thông tin cụ thể
         * Ví dụ: "tôi thích ăn cá", "IP 10.1.2.15"

    ⚠️ LƯU Ý QUAN TRỌNG:
    - KHÔNG chỉ match theo từ khóa giống nhau! Phải hiểu Ý NGHĨA và CHỦ ĐỀ.
    - Ví dụ: "thông tin địa chỉ" ≠ "Server Thông Tin" (khác chủ đề hoàn toàn!)
    - Ví dụ: "ăn cá" và "ăn cá hồi" = cùng chủ đề (Sở Thích Ăn Uống)
    - ⚠️ "danh sách", "ds", "tất cả" → Luôn là câu TỔNG HỢP → core_query_term = "ALL"

    QUY TẮC TRẢ VỀ:
    - Định dạng: `fact_key | Label Tiếng Việt | core_query_term`
    - KHÔNG GIẢI THÍCH.

    VÍ DỤ TÁI SỬ DỤNG (ĐÚNG):
    Query: "lưu thông tin tôi thích ăn cá hồi"
    Context (Fact) hiện tại:
    - Key: so_thich_an_uong (Label: Sở Thích Ăn Uống)
    (CHỦ ĐỀ: Sở thích ăn uống → GIỐNG!)
    Output: so_thich_an_uong | Sở Thích Ăn Uống | ăn cá hồi

    VÍ DỤ TẠO MỚI (ĐÚNG - Khác chủ đề):
    Query: "lưu thông tin địa chỉ nhà tôi ở Hà Nội"
    Context (Fact) hiện tại:
    - Key: server_thong_tin (Label: Server Thông Tin)
    - Key: so_thich_an_uong (Label: Sở Thích Ăn Uống)
    (CHỦ ĐỀ: Địa chỉ cá nhân → KHÁC "server" và "ăn uống" → TẠO MỚI!)
    Output: dia_chi_ca_nhan | Địa Chỉ Cá Nhân | địa chỉ nhà hà nội

    VÍ DỤ TẠO MỚI (ĐÚNG):
    Query: "pass server của tôi là 123456"
    Context (Fact) hiện tại:
    - Key: du_lich (Label: Du Lịch)
    (CHỦ ĐỀ: Server/Mật khẩu → KHÁC "du lịch" → TẠO MỚI!)
    Output: server_thong_tin | Server Thông Tin | pass server
    
    VÍ DỤ TẠO MỚI (ĐÚNG):
    Query: "tôi thích ăn cá"
    Context (Fact) hiện tại:
    - Key: du_lich (Label: Du Lịch)
    (CHỦ ĐỀ: Sở thích ăn uống → KHÁC "du lịch" → TẠO MỚI!)
    Output: so_thich_an_uong | Sở Thích Ăn Uống | ăn cá

    VÍ DỤ HỎI TỔNG HỢP - Trả về ALL (QUAN TRỌNG!):
    Query: "tôi thích ăn gì?"
    Context (Fact) hiện tại:
    - Key: so_thich_an_uong (Label: Sở Thích Ăn Uống)
    (CHỦ ĐỀ: Sở thích ăn uống → GIỐNG! + Có "gì?" → core_query_term = ALL)
    Output: so_thich_an_uong | Sở Thích Ăn Uống | ALL

    VÍ DỤ HỎI TỔNG HỢP - Trả về ALL (QUAN TRỌNG!):
    Query: "danh sách IP công ty"
    Context (Fact) hiện tại:
    - Key: server_thong_tin (Label: Server Thông Tin)
    (CHỦ ĐỀ: Server → GIỐNG! + Có "danh sách" → core_query_term = ALL)
    Output: server_thong_tin | Server Thông Tin | ALL

    VÍ DỤ HỎI TỔNG HỢP - Trả về ALL (QUAN TRỌNG!):
    Query: "ds ip cty"
    Context (Fact) hiện tại:
    - Key: server_thong_tin (Label: Server Thông Tin)
    (CHỦ ĐỀ: Server/IP → GIỐNG! + Có "ds" = "danh sách" → core_query_term = ALL)
    Output: server_thong_tin | Server Thông Tin | ALL

    VÍ DỤ HỎI TỔNG HỢP - Trả về ALL:
    Query: "xem file trong công việc"
    Context (Fact) hiện tại:
    - Key: du_lich (Label: Du Lịch)
    - Key: cong_viec (Label: Công Việc)
    (CHỦ ĐỀ: Công việc → GIỐNG "cong_viec" + Xem TẤT CẢ → core_query_term = ALL!)
    Output: cong_viec | Công Việc | ALL

    Output (key | label | core_query_term):
    """
    
    try:
        resp = await llm.ainvoke(prompt_text)
        raw_output = resp.content.strip().strip("`'\"")
        
        fact_key = "general"
        fact_label = "General"
        core_query_term = question
        
        if "|" in raw_output:
            parts = raw_output.split("|")
            
            if len(parts) >= 3:
                key_part = parts[0].strip().replace(" ", "_")
                label_part = parts[1].strip()
                name_part = parts[2].strip()
                
                if key_part: fact_key = re.sub(r"[^a-z0-9_]", "", key_part.lower())
                if label_part: fact_label = label_part
                if name_part: core_query_term = name_part
                
            elif len(parts) == 2:
                key_part = parts[0].strip().replace(" ", "_")
                label_part = parts[1].strip()
                
                if key_part: fact_key = re.sub(r"[^a-z0-9_]", "", key_part.lower())
                if label_part: fact_label = label_part
                core_query_term = "ALL"
        else:
            key_part = raw_output.replace(" ", "_")
            fact_key = re.sub(r"[^a-z0-9_]", "", key_part.lower())
            fact_label = fact_key
            core_query_term = "ALL"
            
        if not fact_key: fact_key = "general"
        if not fact_label: fact_label = "General"
        if not core_query_term: core_query_term = question
        
        # Save to cache
        _CLASSIFY_CACHE[cache_key] = ((fact_key, fact_label, core_query_term), now)
        print(f"[call_llm_to_classify] 💾 Saved to cache: '{question[:50]}...' -> '{fact_key}'")
        print(f"[call_llm_to_classify] Query: '{question}' -> Key: '{fact_key}' | Label: '{fact_label}' | CoreQuery: '{core_query_term}'")
        
        return fact_key, fact_label, core_query_term
        
    except Exception as e:
        print(f"❌ call_llm_to_classify error: {e}")
        return "general", "General", question


def detect_shared_intent(message: str) -> bool:
    """
    Phát hiện ý định lưu data chung từ message.
    Returns True nếu user muốn lưu data chung cho tất cả users.
    """
    msg_lower = message.lower()
    
    # Các từ khóa rõ ràng
    explicit_keywords = [
        "lưu chung", "luu chung",
        "lưu cho tất cả", "luu cho tat ca",
        "data chung", "thông tin chung", "thong tin chung",
        "ghi chú chung", "ghi chu chung",
        "share cho mọi người", "share cho moi nguoi",
        "công khai", "cong khai",
        "public note", "shared note"
    ]
    
    for kw in explicit_keywords:
        if kw in msg_lower:
            print(f"[detect_shared_intent] Phát hiện từ khóa '{kw}' -> is_shared=True")
            return True
            
    return False
    
    shared_keywords = [
        "lưu chung", "lưu cho tất cả", "lưu cho mọi người",
        "data chung", "thông tin chung", "ghi chú chung",
        "save chung", "shared", "for all users", "for everyone",
        "công khai", "share với mọi người",
    ]
    
    for keyword in shared_keywords:
        if keyword in msg_lower:
            return True
    
    return False

# ============================================================================
# TEXT & TIME HELPERS
# ============================================================================

def get_text_splitter() -> RecursiveCharacterTextSplitter:
    """Tạo text splitter để chia nhỏ documents"""
    return RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        length_function=len,
        is_separator_regex=False,
    )

def timestamp() -> str:
    """Generate timestamp string"""
    return datetime.now().strftime('%Y%m%d-%H%M%S')

async def llm_parse_dt(llm: ChatOpenAI, when_str: str) -> datetime:
    """
    Dùng LLM (GPT) để phân tích thời gian tự nhiên của người dùng.
    Copy từ app.py lines 3691-3720
    """
    import dateutil.parser as dtparser
    
    now_vn = datetime.now(VN_TZ)
    prompt = f"""
Bây giờ là: {now_vn.isoformat()} (múi giờ Asia/Ho_Chi_Minh)

Nhiệm vụ của bạn là phân tích chuỗi thời gian tự nhiên của người dùng và chuyển nó thành một chuỗi ISO 8601 ĐẦY ĐỦ.
Chỉ trả về chuỗi ISO (ví dụ: '2025-11-07T10:00:00+07:00') và KHÔNG CÓ BẤT KỲ GIẢI THÍCH NÀO.

Input: "{when_str}"
Output:
"""
    try:
        resp = await llm.ainvoke(prompt)
        iso_str = resp.content.strip().strip("`'\"")
        
        # Dùng dtparser để parse chuỗi ISO 8601 mà LLM trả về
        from dateutil import parser as dtparser
        dt = dtparser.isoparse(iso_str)
        print(f"[LLM Parse] GPT đã phân tích '{when_str}' -> '{iso_str}'")
        return dt.astimezone(VN_TZ)  # Đảm bảo đúng timezone
        
    except Exception as e:
        print(f"❌ Lỗi llm_parse_dt: {e}. Trả về 'now + 1 min'")
        return now_vn + timedelta(minutes=1)

async def parse_when_to_dt(when_str: str, llm: ChatOpenAI) -> datetime:
    """
    Chuyển tiếng Việt tự nhiên -> datetime (Asia/Ho_Chi_Minh).
    Copy từ app.py lines 3720-3800
    """
    text_raw = (when_str or "").strip().lower()
    if not text_raw:
        raise ValueError("Thiếu thời gian")
    
    now = datetime.now(VN_TZ)
    text_raw = re.sub(r"\s+", " ", text_raw).strip()

    # 1. Logic đơn giản
    m = re.search(r"(trong\s+)?(\d+)\s*(phút|min|phut)\s*(nữa|nua)?", text_raw)
    if m:
        plus_min = int(m.group(2))
        return now + timedelta(minutes=plus_min)

    # Chỉ khớp 'giờ' nếu KHÔNG đi kèm 'sáng/chiều/tối/mai'
    if "sáng" not in text_raw and "chieu" not in text_raw and "tối" not in text_raw and "mai" not in text_raw and "nay" not in text_raw:
        m = re.search(r"(trong\s+)?(\d+)\s*(giờ|gio|g|tiếng|tieng|h)\s*(nữa|nua)?", text_raw)
        if m:
            plus_hour = int(m.group(2))
            return now + timedelta(hours=plus_hour)

    # 2. Logic phức tạp -> Dùng LLM (GPT)
    if not llm:
        print("⚠️ Lỗi parse_when_to_dt: Không tìm thấy llm_logic. Dùng fallback.")
        return now + timedelta(minutes=1)
    
    dt_guess = await llm_parse_dt(llm, text_raw)
    return dt_guess


# ============================================================================
# DATETIME FORMATTING HELPERS
# ============================================================================

def _fmt_dt(dt) -> str:
    """
    Format datetime object to string với timezone.
    Copy từ app.py line 3622
    """
    try:
        return dt.astimezone(VN_TZ).strftime("%Y-%m-%d %H:%M:%S %z")
    except Exception:
        return str(dt)


# ============================================================================
# VECTORSTORE HELPERS (ChromaDB & PGVector compatible)
# ============================================================================

def _vectorstore_query(vectorstore, query_embeddings: list, n_results: int, where: dict = None, where_document: dict = None, include: list = None):
    """
    Universal vectorstore query wrapper - works with both ChromaDB and PGVector.
    Copy từ app.py lines 823-872
    """
    try:
        # Try ChromaDB API first (if _collection exists)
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
                # Convert query_embeddings to single vector
                query_vector = query_embeddings[0] if isinstance(query_embeddings, list) else query_embeddings
                
                # PGVector doesn't support where/where_document in the same way
                # Use similarity_search_with_score_by_vector
                results_with_scores = vectorstore.similarity_search_with_score_by_vector(
                    embedding=query_vector,
                    k=n_results,
                    filter=where  # PGVector uses 'filter' instead of 'where'
                )
                
                # Convert to ChromaDB-like format
                ids = []
                documents = []
                metadatas = []
                distances = []
                
                for doc, score in results_with_scores:
                    # Generate ID from metadata if available
                    doc_id = doc.metadata.get('id', doc.metadata.get('chroma_id', str(hash(doc.page_content))))
                    ids.append(doc_id)
                    documents.append(doc.page_content)
                    metadatas.append(doc.metadata)
                    distances.append(score)
                
                return {
                    "ids": [ids],
                    "documents": [documents],
                    "metadatas": [metadatas],
                    "distances": [distances]
                }
            else:
                raise ValueError(f"Unsupported vectorstore type: {type(vectorstore)}")
    except Exception as e:
        print(f"❌ [VectorStore Query] Error: {e}")
        raise


def _vectorstore_get(vectorstore, where: dict = None, where_document: dict = None, include: list = None, ids: list = None):
    """
    Universal vectorstore get wrapper - works with both ChromaDB and PGVector.
    Copy từ app.py lines 875-936
    """
    try:
        if hasattr(vectorstore, '_collection'):
            return vectorstore._collection.get(
                where=where,
                where_document=where_document,
                include=include or ["documents", "metadatas"],
                ids=ids
            )
        else:
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                # PGVector doesn't have direct get() - use similarity_search with large k
                if ids:
                    # Get specific IDs
                    docs = vectorstore.similarity_search("", k=10000, filter={"id": {"$in": ids}} if where else where)
                else:
                    docs = vectorstore.similarity_search("", k=10000, filter=where)
                
                result_ids = []
                result_docs = []
                result_metas = []
                
                for doc in docs:
                    # Try different ID keys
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


def _vectorstore_delete(vectorstore, ids: list):
    """
    Universal vectorstore delete wrapper - works with both ChromaDB and PGVector.
    Copy từ app.py lines 936-950
    """
    try:
        if hasattr(vectorstore, '_collection'):
            vectorstore._collection.delete(ids=ids)
        else:
            from langchain_postgres.vectorstores import PGVector
            if isinstance(vectorstore, PGVector):
                vectorstore.delete(ids=ids)
            else:
                raise ValueError(f"Unsupported vectorstore type: {type(vectorstore)}")
    except Exception as e:
        print(f"❌ [VectorStore Delete] Error: {e}")
        raise


def _is_not_text_note(content: str, metadata: dict = None) -> bool:
    """
    Kiểm tra xem entry có phải text note thuần không (dùng để filter).
    Returns True nếu KHÔNG phải text note (tức là file, image, reminder, etc.)
    Copy từ note_manager.py logic
    """
    if not content:
        return True
    
    # Bỏ qua các loại entry không phải note thuần
    if content.startswith("[FILE]") or \
       content.startswith("[IMAGE]") or \
       content.startswith("[REMINDER_") or \
       content.startswith("[ERROR_PROCESSING_FILE]") or \
       content.startswith("[FILE_UNSUPPORTED]") or \
       content.startswith("Trích từ tài liệu:") or \
       content.startswith("[WEB_LINK]") or \
       content.startswith("Link video YouTube đã lưu:") or \
       content.startswith("Link trang web đã lưu:") or \
       content.startswith("FACT:"):
        return True
    
    # Check metadata
    if metadata:
        file_type = metadata.get("file_type")
        entry_type = metadata.get("entry_type")
        
        # Bỏ qua file entries
        if file_type in ["file", "image", "pdf", "word", "excel"]:
            return True
        
        # Chỉ lấy note hoặc parent_doc/search_chunk
        if entry_type and entry_type not in ["note", "parent_doc", "search_chunk", "text"]:
            return True
    
    return False


def _llm_filter_for_deletion(llm, query: str, candidates: list) -> list:
    """
    Dùng LLM (sync) để lọc lại kết quả vector search cho việc xóa.
    Copy từ app.py lines 1832-1926
    
    Args:
        llm: ChatOpenAI instance
        query: User query (xóa gì)
        candidates: List of {"id": str, "doc": str}
    
    Returns:
        List[dict]: Filtered candidates
    """
    if not candidates:
        return []
        
    # 1. Tạo danh sách ứng viên
    candidate_list_str = "\n".join([
        f"<item index='{i}'>{item['doc']}</item>" 
        for i, item in enumerate(candidates)
    ])
    
    # 2. Tạo prompt (COPY NGUYÊN từ app.py)
    prompt = f"""Bạn là một bộ lọc thông minh.

Yêu cầu xóa của người dùng (Query): "{query}"

Danh sách các ghi chú ứng viên (Context):
{candidate_list_str}

Nhiệm vụ của bạn:
1. So sánh Query với TỪNG item trong Context.
2. Chỉ trả về (chính xác, không thêm thắt) nội dung của các item NÀO THỰC SỰ KHỚP với Query (về ngữ nghĩa, không phân biệt dấu).
3. Nếu không có item nào khớp, trả về một chuỗi rỗng.
4. KHÔNG giải thích. Chỉ trả về nội dung khớp, mỗi cái trên một dòng.

Ví dụ 1:
Query: "mo trang web"
Context:
<item index='0'>mở trang web https://ocrm...</item>
<item index='1'>tôi thich an coc</item>

Output:
mở trang web https://ocrm...

Ví dụ 2:
Query: "an coc"
Context:
<item index='0'>mở trang web https://ocrm...</item>
<item index='1'>tôi thich an coc</item>

Output:
tôi thich an coc

Ví dụ 3:
Query: "ghi chu linh tinh"
Context:
<item index='0'>mở trang web https://ocrm...</item>
<item index='1'>tôi thich an coc</item>

Output:
(chuỗi rỗng)
"""
    
    try:
        # 3. Gọi LLM (sync)
        resp = llm.invoke(prompt)
        llm_output_text = resp.content.strip()
        
        if not llm_output_text:
            return []
            
        # 4. Lọc lại
        # Lấy các dòng mà LLM trả về
        llm_approved_docs = [line.strip() for line in llm_output_text.split('\n') if line.strip()]
        
        final_list = []
        for candidate in candidates:
            # Nếu nội dung của ứng viên có trong danh sách LLM duyệt -> giữ lại
            if candidate['doc'] in llm_approved_docs:
                final_list.append(candidate)
                
        print(f"[LLM Filter] Đã lọc {len(candidates)} -> còn {len(final_list)} (Query: '{query}')")
        return final_list
        
    except Exception as e:
        print(f"❌ Lỗi _llm_filter_for_deletion: {e}")
        # An toàn: trả về rỗng nếu LLM lỗi
        return []
