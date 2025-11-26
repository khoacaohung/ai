"""
Test Local Embedding Models
Thử nghiệm các mô hình embedding local cho tiếng Việt
"""

from sentence_transformers import SentenceTransformer
import time

# Các mô hình embedding phổ biến cho tiếng Việt
MODELS = {
    "1": {
        "name": "keepitreal/vietnamese-sbert",
        "description": "Mô hình SBERT cho tiếng Việt (Nhẹ, 400MB)",
        "size": "~400MB"
    },
    "2": {
        "name": "VoVanPhuc/sup-SimCSE-VietNamese-phobert-base",
        "description": "SimCSE PhoBERT (Tốt cho tiếng Việt, 500MB)",
        "size": "~500MB"
    },
    "3": {
        "name": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        "description": "Multilingual MiniLM (Hỗ trợ 50+ ngôn ngữ, 420MB)",
        "size": "~420MB"
    },
    "4": {
        "name": "sentence-transformers/all-MiniLM-L6-v2",
        "description": "All-MiniLM (Nhanh nhất, 80MB, Tiếng Anh chủ yếu)",
        "size": "~80MB"
    }
}

def test_model(model_name: str):
    """Test download và sử dụng mô hình"""
    print(f"\n{'='*60}")
    print(f"🔄 Đang tải mô hình: {model_name}")
    print(f"{'='*60}")
    
    start_time = time.time()
    
    try:
        # Download và load model
        model = SentenceTransformer(model_name)
        load_time = time.time() - start_time
        print(f"✅ Tải mô hình thành công! ({load_time:.2f}s)")
        
        # Test với câu tiếng Việt
        sentences = [
            "Tôi muốn xem tất cả ghi chú",
            "Hiển thị các ghi chú đã lưu",
            "Mua sản phẩm máy tính"
        ]
        
        print(f"\n📝 Test embedding với {len(sentences)} câu:")
        for i, sent in enumerate(sentences, 1):
            print(f"  {i}. {sent}")
        
        # Tạo embeddings
        start_embed = time.time()
        embeddings = model.encode(sentences)
        embed_time = time.time() - start_embed
        
        print(f"\n✅ Embedding thành công!")
        print(f"   - Số câu: {len(sentences)}")
        print(f"   - Kích thước vector: {embeddings[0].shape[0]}")
        print(f"   - Thời gian: {embed_time:.3f}s ({embed_time/len(sentences)*1000:.1f}ms/câu)")
        
        # Tính similarity
        from sklearn.metrics.pairwise import cosine_similarity
        import numpy as np
        
        print(f"\n📊 Cosine Similarity:")
        sim_matrix = cosine_similarity(embeddings)
        for i in range(len(sentences)):
            for j in range(i+1, len(sentences)):
                print(f"   Câu {i+1} ↔ Câu {j+1}: {sim_matrix[i][j]:.4f}")
        
        return True
        
    except Exception as e:
        print(f"❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("="*60)
    print("🤖 TEST LOCAL EMBEDDING MODELS")
    print("="*60)
    print("\nCác mô hình có sẵn:\n")
    
    for key, info in MODELS.items():
        print(f"{key}. {info['name']}")
        print(f"   📝 {info['description']}")
        print(f"   💾 {info['size']}")
        print()
    
    choice = input("Chọn mô hình để test (1-4) hoặc 'all' để test tất cả: ").strip()
    
    if choice.lower() == 'all':
        for key in MODELS.keys():
            test_model(MODELS[key]['name'])
    elif choice in MODELS:
        test_model(MODELS[choice]['name'])
    else:
        print("❌ Lựa chọn không hợp lệ!")

if __name__ == "__main__":
    main()
