"""
BGE-M3 Embeddings wrapper tương thích với Langchain
Thay thế OpenAIEmbeddings để tiết kiệm chi phí và tăng tốc độ
"""

from typing import List
from langchain_core.embeddings import Embeddings
from sentence_transformers import SentenceTransformer
import logging
import time

class BGEEmbeddings(Embeddings):
    """
    Wrapper class để sử dụng BGE-M3 với Langchain
    Tương thích 100% với OpenAIEmbeddings interface
    """
    
    def __init__(self, model_name: str = "BAAI/bge-m3"):
        """
        Khởi tạo BGE-M3 model
        
        Args:
            model_name: Tên model trên HuggingFace (mặc định: BAAI/bge-m3)
        """
        self.model_name = model_name
        self._model = None
        logging.info(f"[BGE] Initialized with model: {model_name}")
    
    @property
    def model(self) -> SentenceTransformer:
        """Lazy loading - chỉ load model khi cần"""
        if self._model is None:
            logging.info(f"🔄 [BGE] Loading model {self.model_name}...")
            start = time.time()
            self._model = SentenceTransformer(self.model_name)
            elapsed = time.time() - start
            logging.info(f"✅ [BGE] Model loaded in {elapsed:.2f}s (Vector: 1024 dim)")
        return self._model
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Embed một list các documents
        
        Args:
            texts: List các text cần embed
            
        Returns:
            List các vector embeddings
        """
        if not texts:
            return []
        
        start = time.time()
        embeddings = self.model.encode(
            texts,
            show_progress_bar=False,
            convert_to_numpy=True
        )
        elapsed = time.time() - start
        
        logging.debug(f"[BGE] Embedded {len(texts)} docs in {elapsed:.3f}s ({elapsed/len(texts)*1000:.1f}ms/doc)")
        
        return embeddings.tolist()
    
    def embed_query(self, text: str) -> List[float]:
        """
        Embed một query đơn
        
        Args:
            text: Text cần embed
            
        Returns:
            Vector embedding
        """
        return self.embed_documents([text])[0]
    
    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        """Async version của embed_documents"""
        return self.embed_documents(texts)
    
    async def aembed_query(self, text: str) -> List[float]:
        """Async version của embed_query"""
        return self.embed_query(text)


# Singleton instance để tránh load model nhiều lần
_global_bge_instance = None

def get_bge_embeddings() -> BGEEmbeddings:
    """
    Lấy global BGE embeddings instance (singleton)
    
    Returns:
        BGEEmbeddings instance
    """
    global _global_bge_instance
    if _global_bge_instance is None:
        _global_bge_instance = BGEEmbeddings()
    return _global_bge_instance


if __name__ == "__main__":
    # Test
    logging.basicConfig(level=logging.INFO)
    
    print("="*60)
    print("🧪 TEST BGE EMBEDDINGS WRAPPER")
    print("="*60)
    
    embeddings = get_bge_embeddings()
    
    # Test 1: Single query
    print("\n1️⃣ Test embed_query:")
    vector = embeddings.embed_query("Tôi muốn xem tất cả ghi chú")
    print(f"   Vector length: {len(vector)}")
    print(f"   First 5 values: {vector[:5]}")
    
    # Test 2: Multiple documents
    print("\n2️⃣ Test embed_documents:")
    docs = [
        "Tôi muốn xem tất cả ghi chú",
        "Toi muon xem tat ca ghi chu",
        "Tìm sản phẩm máy tính"
    ]
    vectors = embeddings.embed_documents(docs)
    print(f"   Embedded {len(vectors)} documents")
    print(f"   Each vector has {len(vectors[0])} dimensions")
    
    # Test 3: Similarity
    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np
    
    sim = cosine_similarity(np.array(vectors))
    print("\n3️⃣ Cosine Similarity:")
    print(f"   Doc 1 ↔ Doc 2 (có/không dấu): {sim[0][1]:.4f}")
    print(f"   Doc 1 ↔ Doc 3 (khác chủ đề): {sim[0][2]:.4f}")
    
    print("\n" + "="*60)
    print("✅ BGE Embeddings wrapper hoạt động tốt!")
    print("="*60)
