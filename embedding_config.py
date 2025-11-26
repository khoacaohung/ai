"""
Cấu hình Embedding Model cho hệ thống
Sử dụng BAAI/bge-m3 - Top embedding model cho đa ngôn ngữ
"""

import os
from sentence_transformers import SentenceTransformer
from typing import Optional
import logging

# Global instance
_BGE_M3_MODEL: Optional[SentenceTransformer] = None

def get_bge_m3_model() -> SentenceTransformer:
    """
    Lấy hoặc khởi tạo BGE-M3 model (singleton pattern)
    Model sẽ được cache sau lần load đầu tiên
    """
    global _BGE_M3_MODEL
    
    if _BGE_M3_MODEL is None:
        logging.info("🔄 [BGE-M3] Đang tải mô hình embedding...")
        try:
            _BGE_M3_MODEL = SentenceTransformer('BAAI/bge-m3')
            logging.info("✅ [BGE-M3] Đã tải mô hình thành công!")
            logging.info(f"   - Vector size: 1024 chiều")
            logging.info(f"   - Device: {_BGE_M3_MODEL.device}")
        except Exception as e:
            logging.error(f"❌ [BGE-M3] Lỗi khi tải mô hình: {e}")
            raise
    
    return _BGE_M3_MODEL

def create_embeddings(texts: list[str]) -> list:
    """
    Tạo embeddings cho danh sách text
    
    Args:
        texts: List các câu/đoạn văn bản
        
    Returns:
        List các vector embeddings (mỗi vector có 1024 chiều)
    """
    model = get_bge_m3_model()
    return model.encode(texts, show_progress_bar=False)

def create_embedding(text: str) -> list:
    """
    Tạo embedding cho 1 text đơn
    
    Args:
        text: Câu/đoạn văn bản
        
    Returns:
        Vector embedding (1024 chiều)
    """
    return create_embeddings([text])[0]

# Test function
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    print("="*60)
    print("🧪 TEST BGE-M3 EMBEDDING")
    print("="*60)
    
    # Test 1: Single text
    text = "Tôi muốn xem tất cả ghi chú"
    print(f"\n1️⃣ Test single text: '{text}'")
    
    embedding = create_embedding(text)
    print(f"   ✅ Vector shape: {embedding.shape}")
    print(f"   ✅ First 5 values: {embedding[:5]}")
    
    # Test 2: Multiple texts
    texts = [
        "Tôi muốn xem tất cả ghi chú",
        "Toi muon xem tat ca ghi chu",  # Không dấu
        "Tìm sản phẩm máy tính"
    ]
    print(f"\n2️⃣ Test multiple texts ({len(texts)} câu)")
    
    embeddings = create_embeddings(texts)
    print(f"   ✅ Embeddings shape: {embeddings.shape}")
    
    # Test 3: Similarity
    from sklearn.metrics.pairwise import cosine_similarity
    sim_matrix = cosine_similarity(embeddings)
    
    print(f"\n3️⃣ Cosine Similarity:")
    print(f"   Câu 1 ↔ Câu 2 (có/không dấu): {sim_matrix[0][1]:.4f}")
    print(f"   Câu 1 ↔ Câu 3 (khác chủ đề): {sim_matrix[0][2]:.4f}")
    
    print("\n" + "="*60)
    print("✅ BGE-M3 đã sẵn sàng sử dụng!")
    print("="*60)
